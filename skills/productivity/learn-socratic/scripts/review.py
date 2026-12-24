#!/usr/bin/env python3
"""Opt-in, local review queue for learn-socratic. No server or separate database."""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import workspace as ws

# Days from actual attempt. On-time successes land on days 1, 3, 7, 14, 30.
GAPS = (1, 2, 4, 7, 16, 30)
KINDS = ("recall", "why", "diagnose", "implement", "transfer", "maintain")


def today():
    zone = os.getenv("LEARN_SOCRATIC_TZ")
    return datetime.now(ZoneInfo(zone) if zone else None).date()


def roots(args):
    paths = args.root
    if not paths:
        paths = [os.getenv("LEARN_SOCRATIC_ROOT") or "~/snow-learning/learning"]
        paths += [p for p in os.getenv("LEARN_SOCRATIC_EXTRA_ROOTS", "").split(os.pathsep) if p]
    return list(dict.fromkeys(Path(p).expanduser().resolve() for p in paths))


def identity(topic, ident):
    # Opaque so even a descriptive directory name cannot give the answer away.
    return hashlib.sha256(os.fsencode(topic / ident)).hexdigest()[:24]


def schedule(plan, day, passed):
    """Early success leaves the existing plan alone. A lapse always resets it."""
    if day.isoformat() < plan.get("last_attempt_day", ""):
        raise ValueError("本地日期早于最近记录，请检查时区")
    if passed and day.isoformat() < plan["due"]:
        plan["last_attempt_day"] = day.isoformat()
        return
    count = plan["streak"] + 1 if passed else 0
    if not passed:
        plan.pop("promoted_at", None)
    step = min(count, len(GAPS) - 1)
    plan.update(streak=count, due=(day + timedelta(days=GAPS[step])).isoformat(),
                last_attempt_day=day.isoformat(), kind=KINDS[step])


def load(topic):
    state = ws.read_state(topic / ws.STATE_FILE)
    errors, _ = ws.check_state(topic, state)
    if errors:
        raise ValueError("，".join(errors))
    return state


def cards(args):
    for root in roots(args):
        if root.exists() and not root.is_dir():
            raise ValueError(f"工作区不是目录：{root}")
        for path in ws.topic_dirs(root):
            if getattr(args, "topic", None) and args.topic != path.name:
                continue
            try:
                topic = ws.topic_path(root, path.name)
                state = load(topic)
            except (ValueError, OSError) as error:
                print(f"跳过无效工作区 {path}：{error}", file=sys.stderr)
                continue
            for item in state["subskills"]:
                if "review" in item:
                    yield topic, state, item


def priority(card):
    topic, state, item = card
    last = next((r for r in reversed(state["records"]) if r["subskill"] == item["id"]), {})
    passed = last.get("verdict") == "correct" and last.get("unprompted", False)
    return item["review"]["due"], passed, identity(topic, item["id"])


def queue(args, day):
    selected = cards(args)
    if args.command == "next":
        selected = [c for c in selected if (not args.skill or c[2]["id"] == args.skill)
                    and identity(c[0], c[2]["id"]) not in args.skip]
    all_cards = sorted(selected, key=priority)
    due = [c for c in all_cards if c[2]["review"]["due"] <= day.isoformat()]
    if args.command == "stats":
        return {"scheduled": len(all_cards), "due": len(due),
                "overdue": sum(c[2]["review"]["due"] < day.isoformat() for c in due),
                "maintenance": sum(c[2]["review"]["streak"] >= 5 for c in all_cards)}
    if args.command == "due":
        return [{"id": identity(t, i["id"]), "due": i["review"]["due"]} for t, _, i in due]
    for topic, state, item in all_cards if args.early else due:
        key = identity(topic, item["id"])
        return {"id": key, "revision": ws.revision(state), "prompt": item["review"]["prompt"]}
    future = [i["review"]["due"] for _, _, i in all_cards if i["review"]["due"] > day.isoformat()]
    return {"next_due": min(future, default=None)}


def append_record(state, item, args, question, unprompted):
    history = state["records"]
    history.append({"at": ws.now_iso(), "subskill": item["id"], "question": question,
                    "verdict": args.verdict, "unprompted": unprompted,
                    "misconception": args.misconception})
    del history[:-ws.MAX_RECORDS]
    if args.misconception:
        item["note"] = args.misconception


def result(item):
    p = item["review"]
    return {"due": p["due"], "streak": p["streak"], "kind": p["kind"], "level": item["level"]}


def add(args, day):
    topic = ws.topic_path(roots(args)[0], args.topic)
    if not ws.SLUG.fullmatch(args.skill):
        raise ValueError("无效子技能 ID")
    if not (topic / ws.STATE_FILE).exists():
        ws.init_topic(topic, args.title or args.topic)
    with ws.locked(topic):
        state = load(topic)
        item = next((s for s in state["subskills"] if s["id"] == args.skill), None)
        if item is None:
            item = {"id": args.skill, "name": args.name, "level": 0,
                    "target": state["target_level"], "note": ""}
            state["subskills"].append(item)
            state["focus"] = item["id"]
            state["status"] = "learning"
        if "review" in item:
            raise ValueError("已有计划。用 next --early --topic 和 --skill 取回原题，勿重复建卡")
        plan = item["review"] = {"prompt": args.prompt, "source": args.source}
        schedule(plan, day, False)
        append_record(state, item, args, args.question, False)
        ws.commit_state(topic, state)
    return result(item)


def assess(state, item, args, day):
    plan = item["review"]
    question = args.question or plan["prompt"]
    due = day.isoformat() >= plan["due"]
    passed = args.verdict == "correct" and args.unprompted
    schedule(plan, day, passed)
    if args.prompt:
        plan["prompt"] = args.prompt
    if args.source:
        plan["source"] = args.source
    # Retention alone does not imply mastery. Promotion requires separate evidence.
    if args.promote:
        new_passes = plan["streak"] - plan.get("promoted_at", 0)
        if not due or not passed or new_passes < 2 or item["level"] >= 5:
            raise ValueError("升级需要至少两次独立到期通过，最高 5 级")
        if item["level"] == 3 and args.promote != "practice":
            raise ValueError("4 级需要实际独立完成的证据")
        if item["level"] == 4 and args.promote != "teach":
            raise ValueError("5 级需要讲解和处理边界的证据")
        plan["promoted_at"] = plan["streak"]
        item["level"] += 1
    elif due and args.verdict != "correct":
        item["level"] = max(0, item["level"] - 1)
        if state["status"] == "graduated":
            state["status"] = "learning"
    append_record(state, item, args, question, args.unprompted)
    if args.promote:
        state["records"][-1]["evidence"] = args.promote


def answer(args, day):
    for topic, _, candidate in cards(args):
        if identity(topic, candidate["id"]) != args.id:
            continue
        with ws.locked(topic):
            state = load(topic)
            if ws.revision(state) != args.revision:
                raise ValueError("进度已变化或已记录。重新取题，勿重复提交")
            item = next(s for s in state["subskills"] if s["id"] == candidate["id"])
            if args.command == "evidence":
                return {"source": item["review"]["source"], "note": item.get("note", ""),
                        "level": item["level"], "history":
                            [r for r in state["records"] if r["subskill"] == item["id"]][-3:]}
            assess(state, item, args, day)
            ws.commit_state(topic, state)
        return result(item)
    raise ValueError("找不到复习题，请核对工作区")


def nonempty(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("不能为空")
    return value.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", action="append", type=nonempty,
                        help="可重复，覆盖环境变量。新主题写入第一处")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("due", "stats", "next"):
        query = commands.add_parser(name)
        query.add_argument("--topic")
        if name == "next":
            query.add_argument("--skill")
            query.add_argument("--early", action="store_true", help="也可提前练习")
            query.add_argument("--skip", action="append", default=[], help="本轮跳过此题 ID，可重复")
    add_cmd = commands.add_parser("add", help="把已评估的复述加入次日复习")
    add_cmd.add_argument("topic")
    add_cmd.add_argument("skill")
    add_cmd.add_argument("--title", type=nonempty)
    add_cmd.add_argument("--name", required=True, type=nonempty)
    add_cmd.add_argument("--question", required=True, type=nonempty, help="实际评估的问题")
    record = commands.add_parser("record")
    for cmd in (commands.add_parser("evidence"), record):
        cmd.add_argument("id")
        cmd.add_argument("revision")
    record.add_argument("--question", type=nonempty, help="复述已有主题时实际问的问题")
    record.add_argument("--unprompted", action="store_true")
    record.add_argument("--promote", choices=("concept", "practice", "teach"))
    for sub in (add_cmd, record):
        sub.add_argument("--verdict", required=True, choices=ws.VERDICTS)
        sub.add_argument("--misconception", default="")
        sub.add_argument("--prompt", type=nonempty, required=sub is add_cmd, help="下一题")
        sub.add_argument("--source", type=nonempty, required=sub is add_cmd)
    args = parser.parse_args()
    try:
        handler = {"add": add, "evidence": answer, "record": answer}.get(args.command, queue)
        print(json.dumps(handler(args, today()), ensure_ascii=False))
    except (ValueError, OSError, ZoneInfoNotFoundError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
