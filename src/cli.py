"""Thin CLI wrapper around the pure classifier functions (IO lives here)."""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.classifier import classify_drop, is_misreport, summarise  # noqa: E402


def _read_log(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    records = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def cmd_record(args: argparse.Namespace) -> int:
    obs = {
        "channel": args.channel,
        "last_user_activity_at": args.last_user_activity,
        "last_heartbeat_at": args.last_heartbeat,
        "drop_at": args.drop_at,
        "backgrounded": args.backgrounded,
        "explicit_takeover": args.explicit_takeover,
    }
    with open(args.log, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(obs, ensure_ascii=False) + "\n")
    print(f"recorded drop on {args.channel} at {args.drop_at}")
    return 0


def cmd_classify(args: argparse.Namespace) -> int:
    records = _read_log(args.log)
    if not records:
        print("log is empty")
        return 0
    for record in records:
        result = classify_drop(
            record,
            heartbeat_timeout_seconds=args.heartbeat_timeout,
            takeover_window_seconds=args.takeover_window,
        )
        print(f"{record.get('channel')} @ {record.get('drop_at')}: "
              f"{result['verdict']} ({result['confidence']}) — "
              f"{'; '.join(result['evidence'])}")
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    classified = []
    for record in _read_log(args.log):
        result = classify_drop(
            record,
            heartbeat_timeout_seconds=args.heartbeat_timeout,
            takeover_window_seconds=args.takeover_window,
        )
        merged = dict(record)
        merged["verdict"] = result["verdict"]
        classified.append(merged)
    counts = summarise(classified)
    print(f"total={counts['total']} user_takeover={counts['user_takeover']} "
          f"channel_drop={counts['channel_drop']} unknown={counts['unknown']}")
    misreports = [r for r in classified if is_misreport(r)]
    if misreports:
        print(f"misreports: {len(misreports)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="takeover-vs-drop-log")
    parser.add_argument("--log", default="drops.jsonl")
    parser.add_argument("--heartbeat-timeout", type=int, default=120)
    parser.add_argument("--takeover-window", type=int, default=30)
    sub = parser.add_subparsers(dest="command", required=True)

    p_rec = sub.add_parser("record", help="record one drop observation")
    p_rec.add_argument("--channel", required=True)
    p_rec.add_argument("--last-user-activity", default=None)
    p_rec.add_argument("--last-heartbeat", default=None)
    p_rec.add_argument("--drop-at", required=True)
    p_rec.add_argument("--backgrounded", action="store_true")
    p_rec.add_argument("--explicit-takeover", action="store_true")
    p_rec.set_defaults(func=cmd_record)

    p_cls = sub.add_parser("classify", help="classify every log line")
    p_cls.set_defaults(func=cmd_classify)

    p_sum = sub.add_parser("summary", help="count verdicts")
    p_sum.set_defaults(func=cmd_summary)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
