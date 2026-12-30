import sys
from deltalake import DeltaTable
from gridguard.config import DELTA_STORAGE, path
for t in sys.argv[1:]:
    try:
        dt = DeltaTable(path(t, "s3"), storage_options=DELTA_STORAGE)
        n = sum(a["num_records"] for a in dt.get_add_actions(flatten=True).to_pylist())
        print(t, "v", dt.version(), "rows", n)
    except Exception as e:
        print(t, "absent", type(e).__name__)
