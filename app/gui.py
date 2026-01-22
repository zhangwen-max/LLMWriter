"""图形界面（GUI）"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import subprocess
import threading
from pathlib import Path
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import config, PLANS_DIR, CHAPTERS_DIR, MEMORIES_DIR


class NovelWritingGUI:
    """小说写作系统 GUI"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("网络小说写作系统")
        self.root.geometry("900x700")
        
        # 创建主框架
        self.create_widgets()
        
        # 日志输出
        self.log_text = None
    
    def create_widgets(self):
        """创建界面组件"""
        
        # 创建 Notebook（标签页）
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 标签页 1：生成章节
        self.create_write_tab(notebook)
        
        # 标签页 2：修订章节
        self.create_revise_tab(notebook)
        
        # 标签页 3：更新记忆
        self.create_update_memory_tab(notebook)
        
        # 标签页 4：生成摘要
        self.create_summarize_tab(notebook)
        
        # 标签页 5：其他操作
        self.create_other_tab(notebook)
        
        # 标签页 6：日志查看
        self.create_log_tab(notebook)
    
    def create_write_tab(self, notebook):
        """创建生成章节标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="生成章节")
        
        # 标题
        title = ttk.Label(frame, text="生成章节", font=("Arial", 16, "bold"))
        title.pack(pady=10)
        
        # 章节号
        chapter_frame = ttk.Frame(frame)
        chapter_frame.pack(pady=5, fill=tk.X, padx=20)
        ttk.Label(chapter_frame, text="章节编号：").pack(side=tk.LEFT)
        self.chapter_var = tk.StringVar(value="1")
        chapter_entry = ttk.Entry(chapter_frame, textvariable=self.chapter_var, width=10)
        chapter_entry.pack(side=tk.LEFT, padx=5)
        
        # 写作计划文件
        plan_frame = ttk.Frame(frame)
        plan_frame.pack(pady=5, fill=tk.X, padx=20)
        ttk.Label(plan_frame, text="写作计划：").pack(side=tk.LEFT)
        self.plan_var = tk.StringVar(value="plans/ch_0001.json")
        plan_entry = ttk.Entry(plan_frame, textvariable=self.plan_var, width=40)
        plan_entry.pack(side=tk.LEFT, padx=5)
        ttk.Button(plan_frame, text="浏览", command=self.browse_plan_file).pack(side=tk.LEFT)
        
        # 字数（可选）
        words_frame = ttk.Frame(frame)
        words_frame.pack(pady=5, fill=tk.X, padx=20)
        ttk.Label(words_frame, text="目标字数：").pack(side=tk.LEFT)
        self.words_var = tk.StringVar()
        words_entry = ttk.Entry(words_frame, textvariable=self.words_var, width=10)
        words_entry.pack(side=tk.LEFT, padx=5)
        ttk.Label(words_frame, text="（可选，留空使用计划中的设置）").pack(side=tk.LEFT)
        
        # 选项
        self.validate_var = tk.BooleanVar()
        ttk.Checkbutton(frame, text="生成后进行一致性校验", variable=self.validate_var).pack(pady=5)
        
        # 生成按钮
        ttk.Button(
            frame,
            text="🚀 生成章节",
            command=self.write_chapter,
            style="Accent.TButton"
        ).pack(pady=20)
        
        # 状态标签
        self.write_status = ttk.Label(frame, text="", foreground="green")
        self.write_status.pack(pady=5)
    
    def create_revise_tab(self, notebook):
        """创建修订章节标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="修订章节")
        
        # 标题
        title = ttk.Label(frame, text="修订章节", font=("Arial", 16, "bold"))
        title.pack(pady=10)
        
        # 章节号
        chapter_frame = ttk.Frame(frame)
        chapter_frame.pack(pady=5, fill=tk.X, padx=20)
        ttk.Label(chapter_frame, text="章节编号：").pack(side=tk.LEFT)
        self.revise_chapter_var = tk.StringVar(value="1")
        chapter_entry = ttk.Entry(chapter_frame, textvariable=self.revise_chapter_var, width=10)
        chapter_entry.pack(side=tk.LEFT, padx=5)
        
        # 修改意见文件
        notes_frame = ttk.Frame(frame)
        notes_frame.pack(pady=5, fill=tk.X, padx=20)
        ttk.Label(notes_frame, text="修改意见文件：").pack(side=tk.LEFT)
        self.notes_file_var = tk.StringVar(value="revisions/ch_0001_revision.txt")
        notes_entry = ttk.Entry(notes_frame, textvariable=self.notes_file_var, width=40)
        notes_entry.pack(side=tk.LEFT, padx=5)
        ttk.Button(notes_frame, text="浏览", command=self.browse_notes_file).pack(side=tk.LEFT)
        
        # 选项
        self.update_memory_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(frame, text="修订后自动更新记忆（推荐）", variable=self.update_memory_var).pack(pady=5)
        
        self.no_preserve_style_var = tk.BooleanVar()
        ttk.Checkbutton(frame, text="不保持原有风格", variable=self.no_preserve_style_var).pack(pady=5)
        
        # 修订按钮
        ttk.Button(
            frame,
            text="✏️ 修订章节",
            command=self.revise_chapter,
            style="Accent.TButton"
        ).pack(pady=20)
        
        # 状态标签
        self.revise_status = ttk.Label(frame, text="", foreground="green")
        self.revise_status.pack(pady=5)
    
    def create_update_memory_tab(self, notebook):
        """创建更新记忆标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="更新记忆")
        
        # 标题
        title = ttk.Label(frame, text="更新记忆", font=("Arial", 16, "bold"))
        title.pack(pady=10)
        
        # 说明
        desc = ttk.Label(
            frame,
            text="用于手动修改章节后，重新提取并更新记忆",
            foreground="gray"
        )
        desc.pack(pady=5)
        
        # 章节号
        chapter_frame = ttk.Frame(frame)
        chapter_frame.pack(pady=20, fill=tk.X, padx=20)
        ttk.Label(chapter_frame, text="章节编号：").pack(side=tk.LEFT)
        self.update_memory_chapter_var = tk.StringVar(value="1")
        chapter_entry = ttk.Entry(chapter_frame, textvariable=self.update_memory_chapter_var, width=10)
        chapter_entry.pack(side=tk.LEFT, padx=5)
        
        # 更新按钮
        ttk.Button(
            frame,
            text="🔄 更新记忆",
            command=self.update_memory,
            style="Accent.TButton"
        ).pack(pady=20)
        
        # 状态标签
        self.update_memory_status = ttk.Label(frame, text="", foreground="green")
        self.update_memory_status.pack(pady=5)
    
    def create_summarize_tab(self, notebook):
        """创建生成摘要标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="生成摘要")
        
        # 标题
        title = ttk.Label(frame, text="生成阶段摘要", font=("Arial", 16, "bold"))
        title.pack(pady=10)
        
        # 起始章节
        from_frame = ttk.Frame(frame)
        from_frame.pack(pady=5, fill=tk.X, padx=20)
        ttk.Label(from_frame, text="起始章节：").pack(side=tk.LEFT)
        self.from_chapter_var = tk.StringVar(value="1")
        from_entry = ttk.Entry(from_frame, textvariable=self.from_chapter_var, width=10)
        from_entry.pack(side=tk.LEFT, padx=5)
        
        # 结束章节
        to_frame = ttk.Frame(frame)
        to_frame.pack(pady=5, fill=tk.X, padx=20)
        ttk.Label(to_frame, text="结束章节：").pack(side=tk.LEFT)
        self.to_chapter_var = tk.StringVar(value="30")
        to_entry = ttk.Entry(to_frame, textvariable=self.to_chapter_var, width=10)
        to_entry.pack(side=tk.LEFT, padx=5)
        
        # 阶段名称
        arc_frame = ttk.Frame(frame)
        arc_frame.pack(pady=5, fill=tk.X, padx=20)
        ttk.Label(arc_frame, text="阶段名称：").pack(side=tk.LEFT)
        self.arc_var = tk.StringVar(value="arc_01")
        arc_entry = ttk.Entry(arc_frame, textvariable=self.arc_var, width=20)
        arc_entry.pack(side=tk.LEFT, padx=5)
        
        # 生成按钮
        ttk.Button(
            frame,
            text="📊 生成摘要",
            command=self.summarize_arc,
            style="Accent.TButton"
        ).pack(pady=20)
        
        # 状态标签
        self.summarize_status = ttk.Label(frame, text="", foreground="green")
        self.summarize_status.pack(pady=5)
    
    def create_other_tab(self, notebook):
        """创建其他操作标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="其他操作")
        
        # 标题
        title = ttk.Label(frame, text="其他操作", font=("Arial", 16, "bold"))
        title.pack(pady=10)
        
        # 初始化项目
        ttk.Button(
            frame,
            text="🔧 初始化项目",
            command=self.init_project
        ).pack(pady=10, padx=20, fill=tk.X)
        
        # 重建索引
        ttk.Button(
            frame,
            text="🔍 重建向量库索引",
            command=self.reindex
        ).pack(pady=10, padx=20, fill=tk.X)
        
        # 打开文件夹按钮
        ttk.Separator(frame, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(frame, text="快速打开文件夹：", font=("Arial", 10, "bold")).pack(pady=5)
        
        folders = [
            ("📁 章节目录", CHAPTERS_DIR),
            ("📁 记忆目录", MEMORIES_DIR),
            ("📁 计划目录", PLANS_DIR),
            ("📁 修改意见目录", Path("revisions")),
            ("📁 角色目录", Path("characters")),
        ]
        
        for name, folder_path in folders:
            btn = ttk.Button(
                frame,
                text=name,
                command=lambda p=folder_path: self.open_folder(p)
            )
            btn.pack(pady=2, padx=20, fill=tk.X)
        
        # 状态标签
        self.other_status = ttk.Label(frame, text="", foreground="green")
        self.other_status.pack(pady=10)
    
    def create_log_tab(self, notebook):
        """创建日志查看标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="日志")
        
        # 标题
        title = ttk.Label(frame, text="运行日志", font=("Arial", 16, "bold"))
        title.pack(pady=10)
        
        # 日志文本框
        self.log_text = scrolledtext.ScrolledText(frame, height=30, width=80)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 刷新按钮
        ttk.Button(frame, text="🔄 刷新日志", command=self.refresh_log).pack(pady=5)
    
    def browse_plan_file(self):
        """浏览写作计划文件"""
        filename = filedialog.askopenfilename(
            title="选择写作计划文件",
            initialdir=str(PLANS_DIR),
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if filename:
            # 转换为相对路径
            rel_path = Path(filename).relative_to(Path.cwd())
            self.plan_var.set(str(rel_path))
    
    def browse_notes_file(self):
        """浏览修改意见文件"""
        filename = filedialog.askopenfilename(
            title="选择修改意见文件",
            initialdir=str(Path("revisions")),
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if filename:
            rel_path = Path(filename).relative_to(Path.cwd())
            self.notes_file_var.set(str(rel_path))
    
    def run_command(self, cmd, status_label, success_msg="操作完成！"):
        """在后台线程运行命令"""
        def run():
            try:
                status_label.config(text="正在执行...", foreground="blue")
                self.append_log(f"执行命令: {' '.join(cmd)}\n")
                
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    bufsize=1
                )
                
                # 实时输出日志
                for line in process.stdout:
                    self.append_log(line)
                    self.root.update_idletasks()
                
                process.wait()
                
                if process.returncode == 0:
                    status_label.config(text=success_msg, foreground="green")
                    messagebox.showinfo("成功", success_msg)
                else:
                    status_label.config(text="执行失败，请查看日志", foreground="red")
                    messagebox.showerror("错误", "执行失败，请查看日志标签页")
                    
            except Exception as e:
                status_label.config(text=f"错误: {e}", foreground="red")
                self.append_log(f"错误: {e}\n")
                messagebox.showerror("错误", str(e))
        
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
    
    def append_log(self, text):
        """追加日志"""
        if self.log_text:
            self.log_text.insert(tk.END, text)
            self.log_text.see(tk.END)
            self.root.update_idletasks()
    
    def write_chapter(self):
        """生成章节"""
        chapter = self.chapter_var.get()
        plan = self.plan_var.get()
        
        if not chapter or not plan:
            messagebox.showerror("错误", "请填写章节编号和写作计划")
            return
        
        cmd = ["python", "-m", "app", "write", "--chapter", chapter, "--plan", plan]
        
        if self.words_var.get():
            cmd.extend(["--words", self.words_var.get()])
        
        if self.validate_var.get():
            cmd.append("--validate")
        
        self.run_command(cmd, self.write_status, f"第 {chapter} 章生成完成！")
    
    def revise_chapter(self):
        """修订章节"""
        chapter = self.revise_chapter_var.get()
        notes_file = self.notes_file_var.get()
        
        if not chapter or not notes_file:
            messagebox.showerror("错误", "请填写章节编号和修改意见文件")
            return
        
        if not Path(notes_file).exists():
            messagebox.showerror("错误", f"修改意见文件不存在: {notes_file}")
            return
        
        cmd = ["python", "-m", "app", "revise", "--chapter", chapter, "--notes-file", notes_file]
        
        if self.update_memory_var.get():
            cmd.append("--update-memory")
        
        if self.no_preserve_style_var.get():
            cmd.append("--no-preserve-style")
        
        self.run_command(cmd, self.revise_status, f"第 {chapter} 章修订完成！")
    
    def update_memory(self):
        """更新记忆"""
        chapter = self.update_memory_chapter_var.get()
        
        if not chapter:
            messagebox.showerror("错误", "请填写章节编号")
            return
        
        cmd = ["python", "-m", "app", "update-memory", "--chapter", chapter]
        self.run_command(cmd, self.update_memory_status, f"第 {chapter} 章记忆更新完成！")
    
    def summarize_arc(self):
        """生成摘要"""
        from_chapter = self.from_chapter_var.get()
        to_chapter = self.to_chapter_var.get()
        arc = self.arc_var.get()
        
        if not all([from_chapter, to_chapter, arc]):
            messagebox.showerror("错误", "请填写所有字段")
            return
        
        cmd = ["python", "-m", "app", "summarize", "--from", from_chapter, "--to", to_chapter, "--arc", arc]
        self.run_command(cmd, self.summarize_status, f"阶段摘要 {arc} 生成完成！")
    
    def init_project(self):
        """初始化项目"""
        cmd = ["python", "-m", "app", "init"]
        self.run_command(cmd, self.other_status, "项目初始化完成！")
    
    def reindex(self):
        """重建索引"""
        cmd = ["python", "-m", "app", "reindex"]
        self.run_command(cmd, self.other_status, "索引重建完成！")
    
    def open_folder(self, folder_path):
        """打开文件夹"""
        try:
            if sys.platform == "win32":
                os.startfile(str(folder_path))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(folder_path)])
            else:
                subprocess.Popen(["xdg-open", str(folder_path)])
        except Exception as e:
            messagebox.showerror("错误", f"无法打开文件夹: {e}")
    
    def refresh_log(self):
        """刷新日志"""
        log_file = Path("logs/app.log")
        if log_file.exists():
            try:
                # 尝试多种编码
                encodings = ["utf-8", "utf-8-sig", "gbk", "gb2312"]
                content = None
                for encoding in encodings:
                    try:
                        content = log_file.read_text(encoding=encoding)
                        break
                    except (UnicodeDecodeError, LookupError):
                        continue
                
                if content is None:
                    # 如果所有编码都失败，尝试忽略错误
                    content = log_file.read_text(encoding="utf-8", errors="replace")
                
                self.log_text.delete(1.0, tk.END)
                self.log_text.insert(1.0, content)
                self.log_text.see(tk.END)
            except Exception as e:
                self.log_text.delete(1.0, tk.END)
                self.log_text.insert(1.0, f"读取日志失败: {e}")
        else:
            self.log_text.delete(1.0, tk.END)
            self.log_text.insert(1.0, "日志文件不存在")


def main():
    """启动 GUI"""
    root = tk.Tk()
    
    # 设置样式
    style = ttk.Style()
    style.theme_use("clam")
    
    # 创建应用
    app = NovelWritingGUI(root)
    
    # 运行
    root.mainloop()


if __name__ == "__main__":
    main()

