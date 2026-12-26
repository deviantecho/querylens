"""Entry point for the free, CPU-only public portfolio demo."""

import os
import shutil
from pathlib import Path


def public_hostname(environ=None):
    """Return the configured public hostname, or raise SystemExit if unusable.

    The value is compared verbatim against the Host header, so anything that
    looks like a URL, path or credential (scheme, slashes, @, whitespace)
    would silently never match; reject it at startup instead.
    """
    environ = os.environ if environ is None else environ
    hostname = environ.get("RENDER_EXTERNAL_HOSTNAME") or environ.get("QUERYLENS_PUBLIC_HOST")
    if not hostname or any(c in hostname for c in "/\\@ \t\r\n"):
        raise SystemExit(
            "Set RENDER_EXTERNAL_HOSTNAME or QUERYLENS_PUBLIC_HOST to the public hostname."
        )
    return hostname


def main():
    # Set before importing scientific libraries; the free instance has limited RAM/CPU.
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["QUERYLENS_MODE"] = "intent"
    hostname = public_hostname()
    data_dir = Path(os.environ.get("QUERYLENS_DATA_DIR", ".querylens")).resolve()
    for filename in ["ai-evaluation.json", "benchmark-v1-summary.json"]:
        report = Path("reports") / filename
        if report.is_file():
            (data_dir / "reports").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(report, data_dir / "reports" / filename)

    from querylens.server import make_server
    from querylens.service import Workbench

    workbench = Workbench(data_dir, memory_limit="128MB", threads=1)
    workbench.prune_history()
    server = make_server(
        workbench,
        int(os.environ.get("PORT", "10000")),
        public_demo=True,
        allowed_hosts={hostname},
    )
    print(f"QueryLens public demo listening on port {server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
