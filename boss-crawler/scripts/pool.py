"""Build an offline BOSS job shortlist. Python 3.9+, standard library only."""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit


def canonical(raw):
    try:
        url = urlsplit(raw.strip())
    except ValueError:
        return None
    if url.scheme != "https" or url.netloc.lower() != "www.zhipin.com":
        return None
    if not re.fullmatch(r"/job_detail/[A-Za-z0-9_~-]+\.html", url.path):
        return None
    return "https://www.zhipin.com" + url.path


def rows(path, required):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"{path} 缺少列 {sorted(missing)}")
        for row in reader:
            yield {k: (v or "").strip() for k, v in row.items() if k}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--city", default="")
    parser.add_argument("--history", type=Path)
    args = parser.parse_args()
    seen = set()
    if args.history:
        for row in rows(args.history, {"link"}):
            link = canonical(row["link"])
            if not link:
                raise SystemExit("历史记录含无效链接，请先核对。")
            seen.add(link)
    jobs = []
    counts = Counter()
    for row in rows(args.source, {"公司", "职位", "城市", "link"}):
        link = canonical(row["link"])
        if not link or not all(row[k] for k in ("公司", "职位", "城市")):
            counts["信息或链接无效"] += 1
        elif row.get("已失效", "").lower() in {"1", "是", "true"}:
            counts["已失效"] += 1
        elif args.city and row["城市"].removesuffix("市") != args.city.removesuffix("市"):
            counts["其他城市"] += 1
        elif link in seen:
            counts["重复或历史记录"] += 1
        else:
            seen.add(link)
            job = {k: row.get(k, "") for k in
                   ("公司", "职位", "城市", "岗位要求和职责", "学历", "经验", "技能标签", "薪资")}
            jobs.append(dict(job, link=link))
    if args.output.suffix.lower() != ".json":
        raise SystemExit("输出文件须使用 .json 后缀。")
    try:
        with args.output.open("x", encoding="utf-8") as out:
            json.dump(jobs, out, ensure_ascii=False, indent=2)
    except FileExistsError:
        raise SystemExit("输出文件已存在，请更换文件名。")
    print(json.dumps({"保留": len(jobs), **counts}, ensure_ascii=False))


if __name__ == "__main__":
    main()
