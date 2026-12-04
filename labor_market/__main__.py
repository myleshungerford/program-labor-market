import sys

from labor_market.run import main
from labor_market.settings import SettingsError
from labor_market.acquire.state_proj import DataChangedError

try:
    main()
except (SettingsError, DataChangedError, RuntimeError) as exc:
    # Problems a user can fix: say what to do, without a traceback.
    print(f"\nStopped: {exc}", file=sys.stderr)
    sys.exit(1)
