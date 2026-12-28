import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://huggingface.co/datasets/CryUshio/ashare-market-base/resolve/ff6c1057d6d1fa8e00f7122e999cb3be7f8b5f97/base/"


def download(y):
    path = Path(f"data/five/{y}.parquet")
    if not path.exists():
        tmp = path.with_suffix(".part")
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "3",
                "-C",
                "-",
                BASE + f"5min_clean/year={y}/part-0.parquet",
                "-o",
                str(tmp),
            ],
            check=True,
        )
        tmp.replace(path)
    print(y, path.stat().st_size, flush=True)


if __name__ == "__main__":
    Path("data/five").mkdir(parents=True, exist_ok=True)
    for name in ["daily", "valuation", "adj_factor"]:
        path = Path("data/five") / (("ref" if name == "daily" else name) + ".parquet")
        if not path.exists():
            tmp = path.with_suffix(".part")
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "3",
                    "-C",
                    "-",
                    BASE + name + ".parquet",
                    "-o",
                    str(tmp),
                ],
                check=True,
            )
            tmp.replace(path)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(download, [2026, 2022, 2023, 2024, 2025]))
