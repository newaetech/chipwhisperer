from ..project import Project

import configparser
from pathlib import Path
import numpy as np


def _get_segment_trace_count(cfg_path: Path) -> int | None:
    """Reads numTraces from a segment's config_*.cfg file if present."""
    if not cfg_path.is_file():
        return None

    seg_cfg = configparser.ConfigParser()
    seg_cfg.read(cfg_path)

    for section in ("Trace Config", "Trace Management"):
        if section in seg_cfg and "numtraces" in seg_cfg[section]:
            return seg_cfg.getint(section, "numtraces")

    return None


def load_cwp(cwp_path: str | Path) -> dict[str, np.ndarray]:
    """
    Loads traces, textin, textout, knownkey, and keylist arrays from a
    ChipWhisperer .cwp project, slicing each segment to the trace count
    specified in its corresponding config_*.cfg file.
    """
    cwp = Path(cwp_path).resolve()
    if not cwp.is_file() or cwp.suffix.lower() != ".cwp":
        raise ValueError(f"Expected a valid .cwp file, got: {cwp}")

    traces_dir = cwp.parent / f"{cwp.stem}_data" / "traces"
    if not traces_dir.is_dir():
        raise FileNotFoundError(f"Expected traces directory not found: {traces_dir}")

    cfg = configparser.ConfigParser()
    cfg.read(cwp)
    registered_cfgs = (
        [
            val
            for key, val in cfg["Trace Management"].items()
            if key.startswith("tracefile") and not key.endswith("enabled")
        ]
        if "Trace Management" in cfg
        else []
    )

    cfg_files = (
        [traces_dir / Path(p).name for p in registered_cfgs if Path(p).suffix == ".cfg"]
        if registered_cfgs
        else sorted(traces_dir.glob("config_*.cfg"))
    )

    targets = ("traces", "textin", "textout", "knownkey", "keylist")
    buckets: dict[str, list[np.ndarray]] = {t: [] for t in targets}

    for cfg_file in cfg_files:
        prefix = cfg_file.stem.removeprefix("config_")
        num_traces = _get_segment_trace_count(cfg_file)

        for target in targets:
            npy_file = traces_dir / f"{prefix}{target}.npy"
            if not npy_file.is_file():
                continue

            arr = np.load(npy_file, allow_pickle=True)

            # Slice per-trace arrays to the count recorded in the .cfg file;
            # knownkey is a single project/segment key rather than a per-trace array
            if num_traces is not None and target != "knownkey" and arr.ndim >= 1:
                arr = arr[:num_traces]

            buckets[target].append(arr)

    extracted = {}
    for target, arrays in buckets.items():
        if len(arrays) == 1:
            extracted[target] = arrays[0]
        elif len(arrays) > 1:
            extracted[target] = (
                arrays[0] if target == "knownkey" else np.concatenate(arrays, axis=0)
            )

    if not extracted:
        raise FileNotFoundError(f"No trace .npy files found for project {cwp.name}")

    return extracted

def old_to_new_project(cwp_path: str | Path):
    data = load_cwp(cwp_path)
    proj = Project()
    proj.extend((data['traces'], data['textin'], data['textout'], data['keylist']))
    return proj

# if __name__ == "__main__":
#     data = load_cwp("Lab_4_3.cwp")

#     for name, arr in data.items():
#         print(f"{name:10s} | shape: {str(arr.shape):15s} | dtype: {arr.dtype}")

#     traces = data["traces"]
#     textin = data["textin"]
#     textout = data["textout"]
#     known_key = data["knownkey"]

# if __name__ == "__main__":
#     data = load_cw_zip("sca101.zip")

#     for name, arr in data.items():
#         print(f"{name:10s} | shape: {str(arr.shape):15s} | dtype: {arr.dtype}")

#     # Example access
#     traces = data["traces"]
#     textin = data["textin"]
#     textout = data["textout"]
#     known_key = data["knownkey"]