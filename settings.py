import json
import os

NAMES = json.loads(os.getenv("JUNCTION_NAMES", '{"J1":"W 57th St","J2":"W 56th St","J3":"W 55th St"}'))
LOCATION = os.getenv("LOCATION", "NEW YORK · MANHATTAN")
CORRIDOR = os.getenv("CORRIDOR", "7. Cadde")
