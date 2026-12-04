"""Argparse command-line interface and friendly expected-error boundary."""

import argparse
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation
from typing import List, Optional

from . import __version__, operations
from .io import infer_format, read_subtitles, write_subtitles, write_text
from .qa import check, report
from .units import (DEFAULT_CHECK_CPS, DEFAULT_MAX_DURATION_MS, DEFAULT_MAX_LINE_UNITS,
                    DEFAULT_MIN_DURATION_MS, DEFAULT_SPLIT_CPS)


def offset_ms(value: str) -> int:
    """Parse a signed decimal number followed by s or ms (bare values: s)."""
    match = re.fullmatch(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))(ms|s)?", value)
    if match is None:
        raise argparse.ArgumentTypeError("offset must look like 1.5s or -300ms")
    number = float(match.group(1)) * (1 if match.group(2) == "ms" else 1000)
    if not math.isfinite(number):
        raise argparse.ArgumentTypeError("offset must be finite")
    # Float is only the compatibility/finite-range gate above. Decimal input
    # must retain its millisecond precision, including half-even tie rounding.
    sign, digits, exponent = Decimal(match.group(1)).as_tuple()
    # Tuple construction shifts the scale without inheriting the caller's
    # precision, exponent limits or Decimal arithmetic traps.
    exact = Decimal((sign, digits, exponent + (0 if match.group(2) == "ms" else 3)))
    return round(exact)


def _positive(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a finite positive number")
    return number


def _duration(value: str) -> Decimal:
    """Parse a nonnegative duration in seconds without binary-float loss."""
    try:
        number = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise argparse.ArgumentTypeError("duration must be a finite nonnegative number") from exc
    if not number.is_finite() or number < 0:
        raise argparse.ArgumentTypeError("duration must be a finite nonnegative number")
    return number


def _limits(parser: argparse.ArgumentParser, cps_default: float) -> None:
    parser.add_argument("--max-cps", type=_positive, default=cps_default, help=f"reading units/s (default: {cps_default:g})")
    parser.add_argument("--max-line", type=_positive, default=DEFAULT_MAX_LINE_UNITS, help="max line units (default: 21; CJK-heavy: 18)")


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI and documented per-command options."""
    parser = argparse.ArgumentParser(prog="bisub", description="Two subtitle files in, one perfect bilingual file out.")
    parser.add_argument("--version", action="version", version=f"bisub {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    descriptions = {"convert": "Convert SRT, WebVTT and ASS", "shift": "Shift timestamps; clamp at zero",
                    "split": "Wrap lines and segment fast cues", "merge": "Align two subtitle files by maximum overlap",
                    "fix": "Repair encoding, order, overlaps and empty cues", "check": "Report delivery QA findings",
                    "zhconv": "Convert Chinese cue text using optional OpenCC"}
    for name, description in descriptions.items():
        sub = commands.add_parser(name, help=description, description=description)
        sub.add_argument("input", help="input subtitle file; - for stdin (default format: srt)")
        sub.add_argument("--input-format", "--from", choices=("srt", "vtt", "ass"), help="override input format")
        if name == "convert":
            sub.add_argument("output", help="output file; - for stdout (use --to to specify stream format)")
        elif name != "check":
            sub.add_argument("-o", "--output", default="-", help="output path (default: stdout, in input format)")
        if name != "check":
            sub.add_argument("--output-format", choices=("srt", "vtt", "ass"), help="override output format")
        if name == "convert":
            sub.add_argument("--to", dest="output_format", choices=("srt", "vtt", "ass"), help="output format")
        elif name == "shift":
            sub.add_argument("--by", required=True, type=offset_ms, help="signed offset, e.g. 1.5s or -300ms")
        elif name in ("split", "check"):
            _limits(sub, DEFAULT_SPLIT_CPS if name == "split" else DEFAULT_CHECK_CPS)
        elif name == "merge":
            sub.add_argument("secondary", help="secondary subtitle file; - for stdin")
            sub.add_argument("--secondary-format", choices=("srt", "vtt", "ass"), help="override secondary format")
            sub.add_argument("--swap", action="store_true", help="put secondary text before primary text")
            sub.add_argument("--drop-unmatched", action="store_true", help="discard unpaired cues from either input")
        elif name == "zhconv":
            sub.add_argument("--to", required=True, choices=("tw", "hk", "cn", "t", "s"), help="target Chinese variant")
        if name == "check":
            sub.add_argument("--json", action="store_true", help="emit a machine-readable JSON report")
            sub.add_argument("--strict", action="store_true", help="exit 1 on warnings as well as errors")
            sub.add_argument("--min-duration", type=_duration, default=Decimal("0.5"), help="minimum duration in seconds (default: .5)")
            sub.add_argument("--max-duration", type=_duration, default=Decimal("7"), help="maximum duration in seconds (default: 7)")
    return parser


def _check_command(args: argparse.Namespace, cues: list) -> int:
    durations = []
    for value in (args.min_duration, args.max_duration):
        if not value.is_finite() or not math.isfinite(float(value) * 1000):
            raise ValueError("duration limits are too large")
        # Shift the exact Decimal tuple: multiplication would round to the
        # caller's context and may overflow on an extreme exponent.
        sign, digits, exponent = value.as_tuple()
        durations.append(0 if value < Decimal("0.0005") else
                         round(Decimal((sign, digits, exponent + 3))))
    issues = check(cues, args.max_cps, args.max_line, *durations)
    result = report(issues)
    if args.json:
        output = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    else:
        output = "".join(f"{i.severity.upper()} cue {i.cue_index} [{i.code}]: {i.message}\n" for i in issues)
        output += f"{result['errors']} error(s), {result['warnings']} warning(s)\n"
    write_text("-", output)
    return int(bool(result["errors"] or (args.strict and result["warnings"])))


def _execute(args: argparse.Namespace) -> int:
    if args.command == "merge" and args.input == args.secondary == "-":
        raise ValueError("cannot read both merge inputs from stdin")
    cues = read_subtitles(args.input, args.input_format).cues
    if args.command == "check":
        return _check_command(args, cues)
    if args.command == "shift":
        cues = operations.shift(cues, args.by)
    elif args.command == "split":
        cues = operations.split(cues, args.max_cps, args.max_line)
    elif args.command == "merge":
        secondary = read_subtitles(args.secondary, args.secondary_format).cues
        cues = operations.merge(cues, secondary, args.swap, args.drop_unmatched)
    elif args.command == "fix":
        cues = operations.fix(cues)
    elif args.command == "zhconv":
        cues = operations.zhconv(cues, args.to)
    fmt = args.output_format
    if args.output == "-" and fmt is None:
        fmt = infer_format(args.input, args.input_format, "srt")
    write_subtitles(args.output, cues, fmt)
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """Run bisub; return a process status without swallowing usage errors."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    # argparse mistakes a negative value with a unit suffix for another option.
    arguments = _normalize_offsets(arguments)
    args = build_parser().parse_args(arguments)
    try:
        return _execute(args)
    except (OSError, ValueError, UnicodeError) as exc:
        print(f"bisub: {exc}", file=sys.stderr)
        return 1


def _normalize_offsets(arguments: List[str]) -> List[str]:
    result, position = [], 0
    while position < len(arguments):
        value = arguments[position]
        if value == "--by" and position + 1 < len(arguments) and re.match(r"^-\d|^-\.", arguments[position + 1]):
            result.append("--by=" + arguments[position + 1])
            position += 2
        else:
            result.append(value)
            position += 1
    return result
