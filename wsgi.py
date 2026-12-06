from pathlib import Path
from src.web.app import create_app

db_file = Path(__file__).parent / "data" / "command_center.db"
db_file.parent.mkdir(parents=True, exist_ok=True)
app = create_app(db_path=db_file, seed_demo=True)