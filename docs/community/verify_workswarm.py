"""Import the release ZIPs into an empty WorkSwarm workspace and replay the auditor examples."""
import asyncio
import importlib.metadata as meta
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from jiuwenswarm.server.runtime.skill.skill_manager import SkillManager

packages = Path(sys.argv[1]).resolve()
print("Python", sys.version.split()[0], "WorkSwarm",meta.version("workswarm"), flush=True)
with tempfile.TemporaryDirectory() as directory:
    workspace = Path(directory)
    manager = SkillManager(workspace_dir=directory)
    for name in ("herc-cvar-portfolio-swarm", "portfolio-backtest-audit"):
        path = packages / (name + ".zip")
        response = asyncio.run(manager.handle_skills_import_upload({"path":str(path)}))
        print("IMPORT", name, response.get("success"), flush=True)
        assert response.get("success") is True, response
        installed = next(workspace.rglob(name + "/SKILL.md")).parent
        display = manager._parse_skill_display_md(installed)
        assert set(display) == {"display_name_zh","description_zh","display_name_en","description_en"}
        print("DISPLAY", name, json.dumps(display,ensure_ascii=False), flush=True)
        if name == "portfolio-backtest-audit":
            subprocess.run([sys.executable,"-I","-S",str(installed/"examples/check_examples.py")],check=True)
