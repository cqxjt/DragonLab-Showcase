"""Private Windows dialog invoked by credentials.prompt_key. No network or web view."""
import json
import sys
import tkinter as tk
import win32crypt

SERVICES = {"deepseek": ("DeepSeek", "api.deepseek.com"), "openai": ("OpenAI", "api.openai.com")}


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in SERVICES or sys.stdin.isatty() or sys.stdout.isatty():
        return 2
    entropy = sys.stdin.buffer.read(32)
    if len(entropy) != 32:
        return 2
    provider = sys.argv[1]
    name, domain = SERVICES[provider]
    root = tk.Tk()
    root.title("龙巢 · " + name + " API")
    root.configure(bg="#101b2b")
    root.resizable(False, False)
    root.attributes("-topmost", True)
    panel = tk.Frame(root, bg="#101b2b", padx=25, pady=20)
    panel.pack()

    def label(text, size, color, bold=False):
        widget = tk.Label(panel, text=text, anchor="w", bg="#101b2b", fg=color,
                          font=("Microsoft YaHei UI", size, "bold" if bold else "normal"))
        widget.pack(fill="x", pady=(1, 5))
        return widget

    label("添加 " + name + " API Key", 15, "#f5f9ff", True)
    label("仅发送至 " + domain + "，请核对服务商后再粘贴。", 10, "#bbc9df")
    field = tk.Entry(panel, show="●", exportselection=False, width=46, relief="flat",
                     font=("Consolas", 12), bg="#22344c", fg="#edf4ff", insertbackground="white")
    field.pack(fill="x", ipady=7, pady=(6, 10))
    for event in ("<<Copy>>", "<<Cut>>", "<Button-3>"):
        field.bind(event, lambda e: "break")
    keep = tk.BooleanVar(value=False)
    tk.Checkbutton(panel, text="记住密钥（仅当前 Windows 用户加密保存）", anchor="w",
                   variable=keep, font=("Microsoft YaHei UI", 10), activeforeground="white",
                   activebackground="#101b2b", fg="#e6eefb", bg="#101b2b", selectcolor="#243650"
                   ).pack(fill="x")
    hint = label("默认仅本次运行有效。网页不会收到密钥。", 9, "#8fa9c3")
    controls = tk.Frame(panel, bg="#101b2b")
    controls.pack(fill="x", pady=(12, 0))

    def submit(event=None):
        value = field.get().strip()
        if not (value.startswith("sk-") and 16 <= len(value) <= 1024 and value.isascii()
                and value.isprintable() and " " not in value):
            hint.config(text="请检查粘贴的密钥，须以 sk- 开头且不含空格。", fg="#ffcc75")
            return
        if provider == "deepseek" and value.startswith(("sk-proj-", "sk-svcacct-", "sk-admin-")):
            hint.config(text="看起来是 OpenAI 密钥，请改用 DeepSeek 密钥。", fg="#ffcc75")
            return
        if value.startswith("sk-admin-"):
            hint.config(text="请勿使用管理密钥。", fg="#ffcc75")
            return
        payload = json.dumps(dict(provider=provider, key=value, remember=keep.get())).encode()
        field.delete(0, "end")
        try:
            blob = win32crypt.CryptProtectData(payload, "DragonLab", entropy, None, None, 1)
            sys.stdout.buffer.write(blob)
            sys.stdout.buffer.flush()
        except Exception:
            hint.config(text="Windows 加密失败。已清空输入，没有保存密钥。", fg="#ffcc75")
            return
        root.destroy()

    for title, command, bg, fg in (("确认添加", submit, "#4bdfbd", "#082e2b"),
                                    ("取消", root.destroy, "#273950", "#deebfc")):
        tk.Button(controls, text=title, command=command, bg=bg, fg=fg, relief="flat", width=10,
                  font=("Microsoft YaHei UI", 10, "bold"), cursor="hand2").pack(side="right", padx=(8, 0))
    root.bind("<Escape>", lambda e: root.destroy())
    root.bind("<Return>", submit)
    root.update_idletasks()
    root.geometry("+%d+%d" % ((root.winfo_screenwidth()-root.winfo_reqwidth())//2,
                              (root.winfo_screenheight()-root.winfo_reqheight())//2))
    root.after(60, field.focus_force)
    root.after(1500, lambda: root.attributes("-topmost", False))
    root.after(295000, root.destroy)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
