from pathlib import Path
import sys
bundle = Path(__file__).resolve().parent
checkout = bundle.parent
if (checkout / '14_COMPONENT_RESULTS.py').is_file():
    sys.path[:] = [entry for entry in sys.path if Path(entry).resolve() != bundle]
    sys.path.insert(0, str(checkout))
else:
    sys.path.insert(0, str(bundle))
from components.validation.research_results_gui import main
if __name__=='__main__':main()
