"""Windows shortcut for the same DragonLab installation and loopback service."""
import ctypes
import subprocess
import sys
import time
from pathlib import Path

SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[1]
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
PYTHONW = PYTHON.with_name("pythonw.exe")
ICO = SCRIPT.with_name("DragonLab.ico")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import launch


def install_shortcut():
    from win32com.client import Dispatch
    from win32com.shell import shell, shellcon
    desktop = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOPDIRECTORY, None, 0))
    dest = desktop / "龙巢开发入口.lnk"
    if not all(p.is_file() for p in [PYTHON, PYTHONW, ICO, ROOT / "launch.py"]):
        raise launch.LaunchError("请先按龙巢 README 完成本项目安装。")
    link = Dispatch("WScript.Shell").CreateShortcut(str(dest))
    if dest.exists() and (Path(link.TargetPath) != PYTHONW or str(SCRIPT) not in link.Arguments):
        raise launch.LaunchError("桌面已存在同名的其他快捷方式，原文件已保留。")
    link.TargetPath = str(PYTHONW)
    link.Arguments = f'-I -X utf8 "{SCRIPT}"'
    link.WorkingDirectory = str(ROOT)
    link.IconLocation = f"{ICO},0"
    link.Description = "龙巢 · 实验台主页（自动启动或复用本机龙巢）"
    link.Save()
    return dest


def open_home():
    if launch.running() is None:
        subprocess.Popen([str(PYTHON), "-X", "utf8", "launch.py", "--no-browser"],
                         cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + 24
        while time.monotonic() < deadline:
            time.sleep(.25)
            if launch.running() is not None:
                break
        else:
            raise launch.LaunchError("龙巢启动超时。请双击项目中的「启动龙巢.cmd」查看启动信息。")
    launch.open_browser("home")


if __name__ == "__main__":
    if sys.argv[1:] == ["--install"]:
        print(install_shortcut())
    else:
        try:
            open_home()
        except (OSError, launch.LaunchError) as error:
            detail = str(error) if isinstance(error, launch.LaunchError) else "无法启动龙巢，请检查项目目录和本机环境。"
            ctypes.windll.user32.MessageBoxW(None, detail, "龙巢开发入口", 0x30)
