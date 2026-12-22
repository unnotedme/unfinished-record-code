"""Command line entry point.

    python3 -m ssfa_ingest.cli justice-laws [--chapters H-6,A-0.6 | --all] [--lang en,fr] [--history] [--out DIR]
    python3 -m ssfa_ingest.cli justice-laws-pit [--chapters H-6,A-0.6 | --all] [--lang en,fr] [--until YYYY-MM-DD] [--out DIR]
    python3 -m ssfa_ingest.cli legisinfo [--sessions 44-1,45-1] [--detail auto|all|none] [--reextract] [--out DIR]
    python3 -m ssfa_ingest.cli upload [--data DIR] [--source ID] [--bucket NAME] [--endpoint URL]
    python3 -m ssfa_ingest.cli load [--data DIR] [--source ID] [--psql CMD | --sql-out FILE]

Writes originals to <out>/bronze/, extracted records to <out>/silver/<source>/records.jsonl
and a run report to <out>/silver/<source>/runs/<timestamp>.json.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from .connectors.federal.justice_laws import PILOT_CHAPTERS, JusticeLawsConnector
from .connectors.federal.justice_laws_pit import JusticeLawsPitConnector
from .connectors.federal.legisinfo import LegisInfoConnector
from .load import LoadError, build_sql, plan_load, run_psql
from .s3 import S3Client
from .upload import UploadError, plan_upload, upload
from .storage import BronzeStore


def _json_default(o):
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    raise TypeError(type(o))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ssfa_ingest")
    sub = p.add_subparsers(dest="command", required=True)
    jl = sub.add_parser("justice-laws", help="consolidated federal Acts (XML)")
    group = jl.add_mutually_exclusive_group()
    group.add_argument("--chapters", help=f"comma-separated chapter numbers (default: pilot set of {len(PILOT_CHAPTERS)})")
    group.add_argument("--all", action="store_true", help="every consolidated Act")
    jl.add_argument("--lang", default="en,fr")
    jl.add_argument("--commit", help="pin a specific repository commit")
    jl.add_argument("--reextract", action="store_true",
                    help="rebuild every record from the stored originals, fetching nothing")
    jl.add_argument("--history", action="store_true",
                    help="also fetch every earlier copy from the repository history (uses GITHUB_TOKEN if set)")
    jl.add_argument("--out", default=os.environ.get("SSFA_DATA_ROOT", ".data"))
    rg = sub.add_parser("regulations", help="consolidated federal regulations (XML, same repository as the Acts)")
    rgroup = rg.add_mutually_exclusive_group()
    rgroup.add_argument("--acts", help="only regulations made under these Act chapters, comma-separated")
    rgroup.add_argument("--numbers", help="only these regulation numbers, comma-separated (e.g. SOR/2021-241)")
    rgroup.add_argument("--all", action="store_true", help="every consolidated regulation (about 3,900 per language)")
    rg.add_argument("--lang", default="en,fr")
    rg.add_argument("--commit", help="pin a specific repository commit")
    rg.add_argument("--reextract", action="store_true", help="rebuild every record from the stored originals")
    rg.add_argument("--out", default=os.environ.get("SSFA_DATA_ROOT", ".data"))
    pit = sub.add_parser("justice-laws-pit", help="every version of each Act since 2003 (point-in-time XML, FTP)")
    pgroup = pit.add_mutually_exclusive_group()
    pgroup.add_argument("--chapters", help=f"comma-separated chapter numbers (default: pilot set of {len(PILOT_CHAPTERS)})")
    pgroup.add_argument("--all", action="store_true", help="every Act on the server")
    pit.add_argument("--lang", default="en,fr")
    pit.add_argument("--until", type=date.fromisoformat, help="skip versions starting on or after this date")
    pit.add_argument("--skip-missing", action="store_true",
                     help="record and skip chapters with no point-in-time folder instead of stopping")
    pit.add_argument("--reextract", action="store_true",
                     help="rebuild every record from the stored originals, fetching nothing")
    pit.add_argument("--out", default=os.environ.get("SSFA_DATA_ROOT", ".data"))
    li = sub.add_parser("legisinfo", help="federal bills since 1994 and their stage dates (LEGISinfo JSON)")
    li.add_argument("--sessions", help="comma-separated sessions, e.g. 44-1,45-1 (default: every session from 35-1)")
    li.add_argument("--detail", choices=("auto", "all", "none"), default="auto",
                    help="which bills to fetch one by one: auto = assented bills and sessions under way")
    li.add_argument("--reextract", action="store_true",
                    help="rebuild every record from the stored originals, fetching nothing")
    li.add_argument("--out", default=os.environ.get("SSFA_DATA_ROOT", ".data"))
    up = sub.add_parser("upload", help="copy bronze originals to the S3 bucket (S3_ACCESS_KEY, S3_SECRET_KEY)")
    up.add_argument("--data", default=os.environ.get("SSFA_DATA_ROOT", ".data"))
    up.add_argument("--source", action="append", help="source id (default: every bronze source)")
    up.add_argument("--bucket", default=os.environ.get("S3_BUCKET", "ssfa-data"))
    up.add_argument("--endpoint", default=os.environ.get("S3_ENDPOINT")
                    or f"http://127.0.0.1:{os.environ.get('S3_PORT', '8333')}")
    ld = sub.add_parser("load", help="load silver records into PostgreSQL")
    ld.add_argument("--data", default=os.environ.get("SSFA_DATA_ROOT", ".data"))
    ld.add_argument("--source", action="append", help="source id (default: every source with records)")
    target = ld.add_mutually_exclusive_group()
    target.add_argument("--psql", default=os.environ.get("SSFA_PSQL", "psql -X -q -v ON_ERROR_STOP=1"),
                        help="psql command to pipe the script into")
    target.add_argument("--sql-out", help="write the SQL script here instead of running it")
    cu = sub.add_parser("curated", help="records listed one by one in research/curated/records.json")
    cu.add_argument("--out", default=os.environ.get("SSFA_DATA_ROOT", ".data"))
    cu.add_argument("--manifest", default=str(Path(__file__).resolve().parents[2] / "research/curated/records.json"))
    dx = sub.add_parser("dashboard-export", help="export the dashboard's datasets from Postgres as CSV")
    dx.add_argument("--out", default=str(Path(os.environ.get("SSFA_DATA_ROOT", ".data")) / "dashboard" / "export"))
    dx.add_argument("--dataset", action="append", help="only this dataset (default: all)")
    dx.add_argument("--documents", metavar="URLS_JSON",
                    help="after uploading: write datasets/<name> documents from {name: url} into the export folder")
    args = p.parse_args(argv)

    if args.command == "curated":
        from .connectors.curated import CuratedConnector
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
        out = Path(args.out)
        connector = CuratedConnector(BronzeStore(out / "bronze"), Path(args.manifest), out / "inbox")
        report = connector.run()
        # One silver folder per source, as the loader expects; each gets the run report.
        from dataclasses import replace
        by_source: dict[str, list] = {}
        for r in report.records:
            by_source.setdefault(r.source_id, []).append(r)
        status = 0
        for source_id in sorted(by_source) or [connector.source_id]:
            part = replace(report, records=by_source.get(source_id, []))
            view = type("View", (), {"source_id": source_id})()
            status |= _write_run(view, part, out, {"waiting_for_files": connector.waiting})
        return status
    if args.command == "dashboard-export":
        from .dashboard import dataset_documents, export
        if args.documents:
            docs = dataset_documents(Path(args.out), json.loads(Path(args.documents).read_text()))
            for name, doc in docs.items():
                (Path(args.out) / f"ds_{name}.json").write_text(json.dumps(doc, ensure_ascii=False))
            print(f"wrote {len(docs)} dataset documents to {args.out}")
            return 0
        manifest = export(Path(args.out), names=args.dataset)
        for name, d in manifest["datasets"].items():
            print(f"{name:14} {d['rows']:>7} rows  {d['bytes'] // 1024:>6} KB")
        return 0
    if args.command == "load":
        return _load(args)
    if args.command == "upload":
        return _upload(args)
    if args.command == "legisinfo":
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
        out = Path(args.out)
        connector = LegisInfoConnector(BronzeStore(out / "bronze"), detail=args.detail,
                                       sessions=args.sessions.split(",") if args.sessions else None)
        if args.reextract:
            return _reextract(connector, out / "silver" / connector.source_id)
        report = connector.run()
        return _write_run(connector, report, out, {"mode": f"detail={args.detail}",
                                                   "sessions": sorted(connector.lists)})
    if args.command == "regulations":
        from .connectors.federal.justice_regulations import JusticeRegulationsConnector
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
        out = Path(args.out)
        if not (args.acts or args.numbers or args.all or args.reextract):
            print("choose --acts, --numbers or --all", file=sys.stderr)
            return 2
        connector = JusticeRegulationsConnector(
            BronzeStore(out / "bronze"), languages=args.lang.split(","), commit=args.commit,
            acts=args.acts.split(",") if args.acts else None,
            numbers=args.numbers.split(",") if args.numbers else None)
        if args.reextract:
            return _reextract(connector, out / "silver" / connector.source_id)
        report = connector.run()
        return _write_run(connector, report, out, {"commit": connector.commit,
                                                   "acts": args.acts, "numbers": args.numbers, "all": args.all})
    if args.command == "justice-laws-pit":
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
        out = Path(args.out)
        chapters = None if args.all else (args.chapters.split(",") if args.chapters else PILOT_CHAPTERS)
        connector = JusticeLawsPitConnector(BronzeStore(out / "bronze"), chapters=chapters,
                                            languages=args.lang.split(","), until=args.until,
                                            skip_missing=args.skip_missing)
        if args.reextract:
            return _reextract(connector, out / "silver" / connector.source_id)
        try:
            report = connector.run()
        finally:
            connector.ftp.close()
        return _write_run(connector, report, out, {"mode": "point-in-time", "skipped": connector.skipped})

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    out = Path(args.out)
    chapters = None if args.all else (args.chapters.split(",") if args.chapters else PILOT_CHAPTERS)
    connector = JusticeLawsConnector(BronzeStore(out / "bronze"), chapters=chapters,
                                     languages=args.lang.split(","), commit=args.commit,
                                     history=args.history, api_token=os.environ.get("GITHUB_TOKEN"))
    silver = out / "silver" / connector.source_id
    if args.reextract:
        return _reextract(connector, silver)
    report = connector.run()
    return _write_run(connector, report, out, {"commit": connector.commit,
                                               "mode": "history" if args.history else "current"})


def _write_run(connector, report, out: Path, extra: dict) -> int:
    """Append records to silver, save the run report, print a summary."""
    silver = out / "silver" / connector.source_id
    (silver / "runs").mkdir(parents=True, exist_ok=True)
    with open(silver / "records.jsonl", "a", encoding="utf-8") as fh:
        for r in report.records:
            fh.write(json.dumps(asdict(r), default=_json_default, ensure_ascii=False) + "\n")
    summary = {k: v for k, v in asdict(report).items() if k != "records"}
    summary.update(extra)
    stamp = report.started_at.strftime("%Y%m%dT%H%M%S")
    (silver / "runs" / f"{stamp}.json").write_text(json.dumps(summary, default=_json_default, indent=2))
    print(json.dumps({k: summary[k] for k in (*extra, "discovered", "stored_new", "changed",
                                               "duplicates", "invalid", "failed")}, indent=2))
    return 1 if report.failed or report.invalid else 0


def _reextract(connector, silver: Path) -> int:
    """Append a fresh extraction of every file already in silver; the loader keeps the latest."""
    path = silver / "records.jsonl"
    latest: dict[tuple, dict] = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                r = json.loads(line)
                latest[(r["source_identifier"], r["language"], r["checksum"])] = r
    fresh, failed = [], 0
    for old in latest.values():
        try:
            again = connector.reextract(old)
            fresh.extend(again if isinstance(again, list) else [again])
        except Exception as exc:
            failed += 1
            print(f"{old['source_identifier']} {old['checksum'][:12]}: {exc}", file=sys.stderr)
    with open(path, "a", encoding="utf-8") as fh:
        for r in fresh:
            fh.write(json.dumps(asdict(r), default=_json_default, ensure_ascii=False) + "\n")
    print(json.dumps({"reextracted": len(fresh), "failed": failed}, indent=2))
    return 1 if failed else 0


def _upload(args) -> int:
    access, secret = os.environ.get("S3_ACCESS_KEY"), os.environ.get("S3_SECRET_KEY")
    if not (access and secret):
        print("Set S3_ACCESS_KEY and S3_SECRET_KEY (make upload reads them from .env).", file=sys.stderr)
        return 1
    try:
        items = plan_upload(args.data, args.source)
    except UploadError as exc:
        print(f"Nothing uploaded. {exc}", file=sys.stderr)
        return 1
    print(f"{len(items)} files to check against s3://{args.bucket} at {args.endpoint}", file=sys.stderr)
    report = upload(S3Client(args.endpoint, access, secret), args.bucket, items)
    for e in report.errors:
        print(e, file=sys.stderr)
    print(json.dumps({"uploaded": report.uploaded, "already_there": report.already_there,
                      "megabytes_sent": round(report.bytes_sent / 1e6, 1), "errors": len(report.errors)}, indent=2))
    return 1 if report.errors else 0


def _load(args) -> int:
    try:
        plan = plan_load(args.data, args.source)
    except LoadError as exc:
        print(f"Nothing loaded. {exc}", file=sys.stderr)
        return 1
    sql = build_sql(plan)
    print(f"{len(plan.records)} records, {len(plan.runs)} run reports, {len(plan.snapshots)} snapshots"
          + (f" ({plan.skipped_duplicates} repeated lines skipped)" if plan.skipped_duplicates else ""),
          file=sys.stderr)
    if args.sql_out:
        Path(args.sql_out).write_text(sql, encoding="utf-8")
        print(f"wrote {args.sql_out}", file=sys.stderr)
        return 0
    result = run_psql(sql, args.psql)
    sys.stdout.write(result.stdout)
    if result.returncode:
        sys.stderr.write(result.stderr)
        print("Load failed; the transaction was rolled back.", file=sys.stderr)
    return result.returncode

if __name__ == "__main__":
    sys.exit(main())
