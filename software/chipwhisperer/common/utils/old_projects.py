# import io
# import zipfile
# import numpy as np

import configparser
from pathlib import Path
import numpy as np


def load_cwp(cwp_path: str | Path) -> dict[str, np.ndarray]:
    """
    Loads traces, textin, textout, knownkey, and keylist arrays given the
    path to a ChipWhisperer .cwp project file.
    """
    cwp = Path(cwp_path).resolve()
    if not cwp.is_file() or cwp.suffix.lower() != ".cwp":
        raise ValueError(f"Expected a valid .cwp file, got: {cwp}")

    # ChipWhisperer stores project data in '<project_name>_data/traces/'
    traces_dir = cwp.parent / f"{cwp.stem}_data" / "traces"
    if not traces_dir.is_dir():
        raise FileNotFoundError(f"Expected traces directory not found: {traces_dir}")

    # Parse the .cwp file to check which trace config files are active
    cfg = configparser.ConfigParser()
    cfg.read(cwp)
    registered_cfgs = [
        val for key, val in cfg["Trace Management"].items()
        if key.startswith("tracefile") and key.endswith("enabled") is False
    ] if "Trace Management" in cfg else []

    # Derive prefixes (e.g., 'config_2024.09.17-17.23.08_0.cfg' -> '2024.09.17-17.23.08_0')
    prefixes = [
        Path(p).stem.removeprefix("config_")
        for p in registered_cfgs
        if Path(p).suffix == ".cfg"
    ]

    targets = ("traces", "textin", "textout", "knownkey", "keylist")
    buckets: dict[str, list[np.ndarray]] = {t: [] for t in targets}

    # If the .cwp lists specific trace segments, load only those in order;
    # otherwise fall back to scanning all .npy files in traces_dir
    npy_files = (
        [traces_dir / f"{prefix}{target}.npy" for prefix in prefixes for target in targets]
        if prefixes
        else sorted(traces_dir.glob("*.npy"))
    )

    for npy_file in npy_files:
        if not npy_file.is_file():
            continue
        for target in targets:
            if npy_file.stem.endswith(target):
                buckets[target].append(np.load(npy_file, allow_pickle=True))
                break

    extracted = {}
    for target, arrays in buckets.items():
        if len(arrays) == 1:
            extracted[target] = arrays[0]
        elif len(arrays) > 1:
            # Concatenate multi-segment captures along the trace axis
            extracted[target] = (
                arrays[0] if target == "knownkey" else np.concatenate(arrays, axis=0)
            )

    if not extracted:
        raise FileNotFoundError(f"No trace .npy files found for project {cwp.name}")

    return extracted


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