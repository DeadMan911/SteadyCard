"""CLI: ``scan`` (dry plan) and ``copy --root`` (plan + copy).

``scan`` never writes anything.  ``copy`` requires an explicit ``--root``
(the operator's confirmation is the command itself; the GUI keeps its own
master switch, off by default).  Without ``--root`` copy prints the plan
for the given root-less grouping and exits.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Final

from .copyplan import CopyError, CopyPlan, PlanEntry, build_plan, check_free_space, execute_copy
from .headers import default_families

__all__ = ["main"]

_PROMPT: Final = "\nКопировать по этому плану? [y/N] "


def _plan_line(entry: PlanEntry) -> str:
    parts = [entry.folder, "  <-  ", entry.source.name]
    if entry.action == "already-copied":
        parts.append("  [already-copied]")
    elif entry.action == "skip-date":
        parts.append(f"  [skip: {entry.reason}]")
    elif entry.action == "skip-proxy":
        parts.append(f"  [skip-proxy: {entry.reason}]")
    elif entry.dest.name != entry.source.name:
        parts.append(f"  [{entry.dest.name}]")
    if entry.is_sidecar:
        parts.append("  [служебный XML]")
    if entry.is_proxy:
        parts.append("  [прокси]")
    for facet, reason in sorted(entry.unknown_reasons.items()):
        parts.append(f"  [{facet}: {reason}]")
    return "".join(parts)


def _print_plan(plan: CopyPlan) -> None:
    for entry in plan.entries:
        print(_plan_line(entry))
    total = sum(e.size for e in plan.copy_entries())
    skipped = sum(1 for e in plan.entries if e.action == "skip-date")
    skipped_proxy = sum(1 for e in plan.entries if e.action == "skip-proxy")
    copied_before = sum(1 for e in plan.entries if e.action == "already-copied")
    print(
        f"{len(plan.entries)} файл(ов), {len(plan.folders)} папка(и), "
        f"к копированию {total} байт, already-copied {copied_before}, "
        f"skip-date {skipped}, skip-proxy {skipped_proxy}"
    )


def _scan(card: Path, *, date_filter: str | None = None, proxy_mode: str = "off") -> int:
    plan = build_plan(
        card, None, enabled_families=default_families(), date_filter=date_filter, proxy_mode=proxy_mode
    )
    print("Сухой план (копирование не выполнялось):")
    _print_plan(plan)
    return 0


def _copy(
    card: Path,
    root: Path,
    *,
    assume_yes: bool,
    date_filter: str | None = None,
    proxy_mode: str = "off",
    verify: bool = False,
) -> int:
    plan = build_plan(
        card, root, enabled_families=default_families(), date_filter=date_filter, proxy_mode=proxy_mode
    )
    print(f"План для назначения {root}:")
    _print_plan(plan)
    todo = plan.copy_entries()
    if not todo:
        print("Копировать нечего: все файлы уже скопированы (already-copied).")
        return 0
    fits, free = check_free_space(root, sum(e.size for e in todo))
    if not fits:
        print(f"Ошибка: не хватает места в папке назначения (свободно {free} байт).")
        return 1
    if not assume_yes:
        answer = input(_PROMPT).strip().lower()
        if answer not in {"y", "yes", "д", "да"}:
            print("Отменено: копирование не выполнялось.")
            return 0
    try:
        summary = execute_copy(plan, verify=verify)
    except CopyError as exc:
        print(f"Ошибка: {exc}")
        return 1
    if summary.ok:
        check_word = "размеров и sha256" if verify else "размеров"
        print(
            f"Скопировано {len(summary.copied)} файл(ов); проверка {check_word}: OK; "
            "ledger и отчёт в папке назначения."
        )
        return 0
    print(
        f"Скопировано {len(summary.copied)} файл(ов); ошибок проверки: {len(summary.failed)} "
        "(перезапуск перескопирует проблемные файлы)."
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mediaingest", description="Media card ingest by proven metadata")
    sub = parser.add_subparsers(dest="command", required=True)
    scan_parser = sub.add_parser("scan", help="print dry-run folder plan for a card/folder")
    scan_parser.add_argument("path", type=Path, help="card root or folder to scan")
    scan_parser.add_argument("--date", type=str, help="audio date filter (YYYY-MM-DD, BWF bext date)")
    scan_parser.add_argument(
        "--proxy",
        choices=["sub", "resolve"],
        help="transfer proxies: sub = <folder> SUB unchanged, resolve = Resolve Studio Proxy layout",
    )
    copy_parser = sub.add_parser("copy", help="plan and copy a card into a session root")
    copy_parser.add_argument("path", type=Path, help="card root or folder to copy from")
    copy_parser.add_argument("--root", type=Path, help="session root (required for real copying)")
    copy_parser.add_argument("--yes", action="store_true", help="skip the interactive confirmation")
    copy_parser.add_argument(
        "--verify",
        action="store_true",
        help="verify each copy with sha256 against the source (mismatch deletes the copy)",
    )
    copy_parser.add_argument("--date", type=str, help="audio date filter (YYYY-MM-DD, BWF bext date)")
    copy_parser.add_argument(
        "--proxy",
        choices=["sub", "resolve"],
        help="transfer proxies: sub = <folder> SUB unchanged, resolve = Resolve Studio Proxy layout",
    )
    args = parser.parse_args(argv)
    if args.command == "scan":
        if not args.path.is_dir():
            parser.error(f"not a directory: {args.path}")
        return _scan(args.path, date_filter=args.date, proxy_mode=args.proxy or "off")
    if args.command == "copy":
        if not args.path.is_dir():
            parser.error(f"not a directory: {args.path}")
        if args.root is None:
            plan = build_plan(
                args.path,
                None,
                enabled_families=default_families(),
                date_filter=args.date,
                proxy_mode=args.proxy or "off",
            )
            print("Назначение не задано — только план (копирования не было):")
            _print_plan(plan)
            return 0
        return _copy(
            args.path,
            args.root,
            assume_yes=args.yes,
            date_filter=args.date,
            proxy_mode=args.proxy or "off",
            verify=args.verify,
        )
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
