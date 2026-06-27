#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import subprocess
import threading
import time
import os
import sys
import json
import shutil
from datetime import datetime

CONFIG_FILE = "config.json"

class StreamRecorder:
    def __init__(self, root):
        self.root = root
        self.root.title("直播流录制工具")
        self.root.geometry("620x240")
        self.root.resizable(False, False)

        self.url_var = tk.StringVar(value="")
        self.is_recording = False
        self.ffmpeg_proc = None
        self.current_url = ""
        self.record_path = ""
        self.record_start_time = 0
        self.record_file_path = ""

        self.external_vlc_proc = None

        self.config = self.load_config()
        self._create_ui()
        self.update_status()

    def load_config(self):
        default = {
            "save_folder": os.path.expanduser("~/Downloads"),
            "format": ".ts",
            "prefix": "record",
            "sources": []
        }
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    for k in default:
                        if k not in loaded:
                            loaded[k] = default[k]
                    if not isinstance(loaded.get("sources"), list):
                        loaded["sources"] = []
                    return loaded
            except:
                return default
        return default

    def save_config(self):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=2)

    def _create_ui(self):
        main_frame = ttk.Frame(self.root, padding=12)
        main_frame.pack(fill=tk.BOTH, expand=True)

        main_frame.grid_columnconfigure(0, weight=0)
        main_frame.grid_columnconfigure(1, weight=1)   # 输入框列拉伸
        main_frame.grid_columnconfigure(2, weight=0)

        default_font = ("Helvetica", 13)
        bold_font = ("Helvetica", 13, "bold")

        # --- 第一行：地址输入 + 保存/编辑 ---
        ttk.Label(main_frame, text="直播源地址:", font=default_font, foreground="white").grid(row=0, column=0, padx=(0, 8), sticky=tk.W)

        self.url_combo = ttk.Combobox(main_frame, textvariable=self.url_var, font=default_font, width=35)
        self.url_combo.grid(row=0, column=1, padx=(0, 0), sticky=tk.EW)
        self.url_combo.bind("<<ComboboxSelected>>", self._on_source_selected)

        btn_group = ttk.Frame(main_frame)
        btn_group.grid(row=0, column=2, padx=(0, 0), sticky=tk.E)

        self.save_source_btn = ttk.Button(btn_group, text="保存源", command=self.save_current_source, width=8)
        self.save_source_btn.pack(side=tk.LEFT, padx=(0, 4))

        self.edit_source_btn = ttk.Button(btn_group, text="编辑源", command=self.open_edit_window, width=8)
        self.edit_source_btn.pack(side=tk.LEFT, padx=(0, 0))

        # --- 第二行：播放 + 停止 ---
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=1, column=1, sticky=tk.W, pady=6, padx=(3, 0))

        self.play_btn = ttk.Button(button_frame, text="播放", command=self.play_external, width=8)
        self.play_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.stop_btn = ttk.Button(button_frame, text="停止", command=self.stop_external_and_recording, width=8)
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 0))

        # --- 状态区域 ---
        style = ttk.Style()
        style.configure("TLabelframe.Label", foreground="white")

        status_frame = ttk.LabelFrame(main_frame, text="状态", padding=8)
        status_frame.grid(row=2, column=0, columnspan=3, sticky=tk.EW, pady=8)

        self.status_label = ttk.Label(
            status_frame,
            text="就绪 | 点击「播放」可打开外部播放器",
            font=default_font,
            foreground="white"
        )
        self.status_label.pack(anchor=tk.W)

        info_frame = ttk.Frame(main_frame)
        info_frame.grid(row=3, column=0, columnspan=3, sticky=tk.EW, pady=4)

        self.record_status_label = ttk.Label(
            info_frame,
            text="未录制",
            font=bold_font,
            foreground="white"
        )
        self.record_status_label.pack(anchor=tk.W)

        # --- 底部行：录制、外部播放、设置、提示 ---
        bottom_frame = ttk.Frame(main_frame)
        bottom_frame.grid(row=4, column=0, columnspan=3, sticky=tk.EW, pady=6)

        self.record_btn = ttk.Button(bottom_frame, text="开始录制", command=self.toggle_record, width=12)
        self.record_btn.pack(side=tk.LEFT, padx=2)

        self.ext_btn = ttk.Button(bottom_frame, text="外部播放", command=self.play_external, width=10)
        self.ext_btn.pack(side=tk.LEFT, padx=4)

        # 设置按钮：改为 ttk.Button，与其它按钮样式一致
        self.setting_btn = ttk.Button(bottom_frame, text="设置", command=self.open_settings, width=10)
        self.setting_btn.pack(side=tk.LEFT, padx=4)

        ttk.Label(bottom_frame, text="(录制独立于播放)", foreground="white").pack(side=tk.LEFT, padx=8)

        self._refresh_source_list()

    # ---------- 源管理 ----------
    def _refresh_source_list(self):
        sources = self.config.get("sources", [])
        names = [src["name"] for src in sources if src.get("name")]
        self.url_combo['values'] = names

    def _on_source_selected(self, event):
        selected_name = self.url_var.get().strip()
        if not selected_name:
            return
        sources = self.config.get("sources", [])
        for src in sources:
            if src.get("name") == selected_name:
                self.url_var.set(src.get("url", ""))
                break

    def save_current_source(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("提示", "请先输入直播源地址")
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("保存直播源")
        dialog.geometry("420x120")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="请输入该直播源的名称：", foreground="white").pack(pady=(12, 4))

        name_var = tk.StringVar()
        entry = ttk.Entry(dialog, textvariable=name_var, font=("Helvetica", 12))
        entry.pack(padx=20, pady=4, fill=tk.X)
        entry.focus_set()

        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=8)

        def on_ok():
            name = name_var.get().strip()
            if not name:
                messagebox.showwarning("提示", "名称不能为空")
                return
            sources = self.config.get("sources", [])
            for i, src in enumerate(sources):
                if src.get("name") == name:
                    if messagebox.askyesno("重复名称", f"已存在名为 '{name}' 的源，是否覆盖？"):
                        sources[i]["url"] = url
                        self.save_config()
                        self._refresh_source_list()
                        self.status_label.config(text=f"源 '{name}' 已更新", foreground="#00AA00")
                        dialog.destroy()
                    return
            sources.append({"name": name, "url": url})
            self.config["sources"] = sources
            self.save_config()
            self._refresh_source_list()
            self.status_label.config(text=f"源 '{name}' 已保存", foreground="#00AA00")
            dialog.destroy()

        ok_btn = ttk.Button(btn_frame, text="保存", command=on_ok, width=8)
        ok_btn.pack(side=tk.LEFT, padx=5)
        style = ttk.Style()
        style.configure("White.TButton", foreground="white")
        ok_btn.configure(style="White.TButton")

        cancel_btn = ttk.Button(btn_frame, text="取消", command=dialog.destroy, width=8)
        cancel_btn.pack(side=tk.LEFT, padx=5)

        entry.bind("<Return>", lambda e: on_ok())

    # ---------- 编辑源窗口（输入框宽度76） ----------
    def open_edit_window(self):
        win = tk.Toplevel(self.root)
        win.title("编辑直播源")
        win.geometry("620x420")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        modified = False

        tree_frame = ttk.Frame(win)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(10, 5))

        columns = ("名称", "地址")
        tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=8)
        tree.heading("名称", text="名称")
        tree.heading("地址", text="地址")
        tree.column("名称", width=180, anchor="w")
        tree.column("地址", width=380, anchor="w")
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=tree.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        tree.configure(yscrollcommand=scrollbar.set)

        sources = self.config.get("sources", [])
        for src in sources:
            tree.insert("", tk.END, values=(src["name"], src["url"]))

        # 编辑区域
        edit_frame = ttk.Frame(win)
        edit_frame.pack(fill=tk.X, padx=10, pady=5)

        edit_frame.grid_columnconfigure(0, weight=0)
        edit_frame.grid_columnconfigure(1, weight=0)

        ttk.Label(edit_frame, text="名称:", foreground="white").grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
        name_entry = ttk.Entry(edit_frame, font=("Helvetica", 12), width=76)
        name_entry.grid(row=0, column=1, sticky=tk.W, padx=(0, 0))

        ttk.Label(edit_frame, text="地址:", foreground="white").grid(row=1, column=0, sticky=tk.W, padx=(0, 8))
        url_entry = ttk.Entry(edit_frame, font=("Helvetica", 12), width=76)
        url_entry.grid(row=1, column=1, sticky=tk.W, padx=(0, 0))

        def on_select(event):
            selected = tree.selection()
            if selected:
                values = tree.item(selected[0], "values")
                if values:
                    name_entry.delete(0, tk.END)
                    name_entry.insert(0, values[0])
                    url_entry.delete(0, tk.END)
                    url_entry.insert(0, values[1])

        tree.bind("<<TreeviewSelect>>", on_select)

        confirm_frame = ttk.Frame(win)
        confirm_frame.pack(fill=tk.X, padx=10, pady=5)

        def confirm_add():
            nonlocal modified
            selected = tree.selection()
            if not selected:
                messagebox.showwarning("提示", "请先在列表中选择一行，或点击「新建」添加新行")
                return
            name = name_entry.get().strip()
            url = url_entry.get().strip()
            if not name:
                messagebox.showwarning("提示", "名称不能为空")
                return
            if not url:
                messagebox.showwarning("提示", "地址不能为空")
                return
            for item in tree.get_children():
                if item != selected[0]:
                    values = tree.item(item, "values")
                    if values and values[0] == name:
                        if not messagebox.askyesno("重复名称", f"已存在名为 '{name}' 的源，是否覆盖？"):
                            return
                        break
            tree.item(selected[0], values=(name, url))
            tree.selection_set(selected[0])
            name_entry.delete(0, tk.END)
            url_entry.delete(0, tk.END)
            modified = True
            self.status_label.config(text=f"已更新行: {name}", foreground="#00AA00")

        confirm_btn = ttk.Button(confirm_frame, text="确定", command=confirm_add, width=10)
        confirm_btn.pack(side=tk.LEFT, padx=(0, 10))

        # 底部按钮
        btn_frame = ttk.Frame(win)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)

        def new_entry():
            nonlocal modified
            tree.insert("", tk.END, values=("", ""))
            children = tree.get_children()
            if children:
                tree.selection_set(children[-1])
                name_entry.delete(0, tk.END)
                url_entry.delete(0, tk.END)
                name_entry.focus_set()
                modified = True

        new_btn = ttk.Button(btn_frame, text="新建", command=new_entry, width=8)
        new_btn.pack(side=tk.LEFT, padx=(0, 8))

        def delete_selected():
            nonlocal modified
            selected = tree.selection()
            if not selected:
                messagebox.showwarning("提示", "请先选择要删除的源")
                return
            if messagebox.askyesno("确认删除", "确定要删除选中的直播源吗？"):
                tree.delete(selected[0])
                name_entry.delete(0, tk.END)
                url_entry.delete(0, tk.END)
                modified = True

        del_btn = tk.Button(btn_frame, text="删除", command=delete_selected, width=8, fg="red", bg="SystemButtonFace")
        del_btn.pack(side=tk.LEFT, padx=(0, 8))

        def save_changes():
            nonlocal modified
            new_sources = []
            for item in tree.get_children():
                values = tree.item(item, "values")
                if values and values[0] and values[1]:
                    new_sources.append({"name": values[0], "url": values[1]})
            self.config["sources"] = new_sources
            self.save_config()
            self._refresh_source_list()
            modified = False
            self.status_label.config(text="源列表已更新", foreground="#00AA00")
            messagebox.showinfo("成功", "直播源列表已保存")

        save_btn = ttk.Button(btn_frame, text="保存", command=save_changes, width=8)
        save_btn.pack(side=tk.LEFT, padx=(0, 8))

        def export_sources():
            data = []
            for item in tree.get_children():
                values = tree.item(item, "values")
                if values and values[0] and values[1]:
                    data.append({"name": values[0], "url": values[1]})
            if not data:
                messagebox.showwarning("提示", "列表为空，无需导出")
                return
            file_path = filedialog.asksaveasfilename(
                defaultextension=".json",
                filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")],
                title="导出直播源列表"
            )
            if file_path:
                try:
                    with open(file_path, "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=2, ensure_ascii=False)
                    messagebox.showinfo("成功", f"已导出到 {file_path}")
                except Exception as e:
                    messagebox.showerror("错误", f"导出失败: {e}")

        export_btn = ttk.Button(btn_frame, text="导出", command=export_sources, width=8)
        export_btn.pack(side=tk.LEFT, padx=(0, 8))

        def import_sources():
            nonlocal modified
            file_path = filedialog.askopenfilename(
                defaultextension=".json",
                filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")],
                title="导入直播源列表"
            )
            if not file_path:
                return
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    imported = json.load(f)
                if not isinstance(imported, list) or not all(isinstance(i, dict) and "name" in i and "url" in i for i in imported):
                    raise ValueError("无效的JSON格式")
                for item in tree.get_children():
                    tree.delete(item)
                for entry in imported:
                    tree.insert("", tk.END, values=(entry["name"], entry["url"]))
                modified = True
                self.status_label.config(text="已导入数据，请点击「保存」生效", foreground="#00AA00")
                messagebox.showinfo("成功", f"已导入 {len(imported)} 条记录，点击「保存」永久保存")
            except Exception as e:
                messagebox.showerror("错误", f"导入失败: {e}")

        import_btn = ttk.Button(btn_frame, text="导入", command=import_sources, width=8)
        import_btn.pack(side=tk.LEFT, padx=(0, 8))

        def on_closing():
            if modified:
                if messagebox.askyesno("未保存的修改", "有修改尚未保存，是否现在保存？"):
                    save_changes()
            win.destroy()

        close_btn = ttk.Button(btn_frame, text="关闭", command=on_closing, width=8)
        close_btn.pack(side=tk.LEFT)

        if tree.get_children():
            tree.selection_set(tree.get_children()[0])
            on_select(None)

        win.protocol("WM_DELETE_WINDOW", on_closing)

    # ---------- 外部播放控制 ----------
    def play_external(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("提示", "请输入直播源 URL")
            return
        if self.external_vlc_proc:
            try:
                self.external_vlc_proc.terminate()
                self.external_vlc_proc = None
                self.status_label.config(text="已关闭旧播放器", foreground="#888888")
            except:
                pass
        try:
            self.external_vlc_proc = subprocess.Popen(
                ["open", "-a", "VLC", url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            self.status_label.config(text="已启动外部播放器", foreground="#0066CC")
            print("[调试] 外部 VLC 已启动")
        except Exception as e:
            messagebox.showerror("错误", f"启动外部播放器失败: {e}")

    def stop_external_and_recording(self):
        if self.external_vlc_proc:
            try:
                self.external_vlc_proc.terminate()
                self.external_vlc_proc = None
                self.status_label.config(text="已关闭外部播放器", foreground="#888888")
            except:
                pass
        if self.is_recording:
            self._stop_recording_internal()

    # ---------- 录制功能 ----------
    def toggle_record(self):
        if self.is_recording:
            self._stop_recording_internal()
        else:
            self._start_recording()

    def _start_recording(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("提示", "请输入直播源 URL")
            return

        self.current_url = url

        folder = self.config["save_folder"]
        if not os.path.exists(folder):
            try:
                os.makedirs(folder)
            except:
                folder = os.path.expanduser("~/Downloads")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = self.config["prefix"]
        ext = self.config["format"]
        filename = f"{prefix}_{timestamp}{ext}"
        full_path = os.path.join(folder, filename)

        self.record_file_path = full_path
        self.record_start_time = time.time()
        self.record_path = full_path

        self.status_label.config(text="正在连接录制...", foreground="#CC5500")
        self.record_btn.config(state=tk.DISABLED, text="连接中...")

        cmd = [
            "ffmpeg",
            "-reconnect", "1",
            "-reconnect_streamed", "1",
            "-reconnect_delay_max", "5",
            "-timeout", "10000000",
            "-i", self.current_url,
            "-c", "copy",
            "-y",
            full_path
        ]

        try:
            self.ffmpeg_proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            self.is_recording = True
            self.record_btn.config(state=tk.NORMAL, text="停止录制")
            self.status_label.config(text="正在录制...", foreground="#0066CC")
            threading.Thread(target=self._monitor_ffmpeg, daemon=True).start()
        except FileNotFoundError:
            messagebox.showerror("错误", "未找到 ffmpeg，请执行: brew install ffmpeg")
            self.status_label.config(text="FFmpeg 未安装", foreground="#CC0000")
            self.record_btn.config(state=tk.NORMAL, text="开始录制")
        except Exception as e:
            messagebox.showerror("错误", f"启动录制失败: {str(e)}")
            self.status_label.config(text="录制启动失败", foreground="#CC0000")
            self.record_btn.config(state=tk.NORMAL, text="开始录制")

    def _stop_recording_internal(self):
        if not self.ffmpeg_proc or not self.is_recording:
            return

        self.is_recording = False
        self.status_label.config(text="正在结束录制...", foreground="#CC5500")
        self.record_btn.config(state=tk.DISABLED, text="结束中...")

        try:
            self.ffmpeg_proc.stdin.write(b"q")
            self.ffmpeg_proc.stdin.flush()
            self.ffmpeg_proc.wait(timeout=5)
        except Exception:
            self.ffmpeg_proc.terminate()
        finally:
            self.ffmpeg_proc = None
            self.record_btn.config(state=tk.NORMAL, text="开始录制")
            self.status_label.config(text="录制已停止", foreground="#888888")
            self.record_start_time = 0
            self.record_file_path = ""
            messagebox.showinfo("完成", f"流已保存至:\n{self.record_path}")

    def _monitor_ffmpeg(self):
        if self.ffmpeg_proc:
            self.ffmpeg_proc.wait()
            if self.is_recording:
                self.root.after(0, self._reset_record_ui)

    def _reset_record_ui(self):
        self.is_recording = False
        self.record_btn.config(state=tk.NORMAL, text="开始录制")
        self.status_label.config(text="录制意外中断", foreground="#CC0000")
        self.ffmpeg_proc = None
        self.record_start_time = 0
        self.record_file_path = ""

    # ---------- 状态更新 ----------
    def update_status(self):
        if self.is_recording and self.record_file_path and os.path.exists(self.record_file_path):
            try:
                file_size = os.path.getsize(self.record_file_path)
                if file_size < 1024 * 1024:
                    size_str = f"{file_size/1024:.1f} KB"
                elif file_size < 1024 * 1024 * 1024:
                    size_str = f"{file_size/(1024*1024):.2f} MB"
                else:
                    size_str = f"{file_size/(1024*1024*1024):.2f} GB"

                elapsed = time.time() - self.record_start_time
                hours = int(elapsed // 3600)
                minutes = int((elapsed % 3600) // 60)
                seconds = int(elapsed % 60)
                if hours > 0:
                    duration_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                else:
                    duration_str = f"{minutes:02d}:{seconds:02d}"

                folder = os.path.dirname(self.record_file_path)
                usage = shutil.disk_usage(folder)
                free_bytes = usage.free
                if free_bytes < 1024 * 1024 * 1024:
                    free_str = f"{free_bytes/(1024*1024):.1f} MB"
                else:
                    free_str = f"{free_bytes/(1024*1024*1024):.2f} GB"

                text = f"已保存: {size_str}  时长: {duration_str}  磁盘剩余: {free_str}"
                self.record_status_label.config(text=text, foreground="#0055AA")
            except Exception:
                self.record_status_label.config(text="录制中... (读取文件信息中)", foreground="#CC5500")
        else:
            self.record_status_label.config(text="未录制", foreground="white")

        self.root.after(1000, self.update_status)

    # ---------- 设置窗口 ----------
    def open_settings(self):
        win = tk.Toplevel(self.root)
        win.title("录制设置")
        win.geometry("400x220")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        cfg = self.config
        default_font = ("Helvetica", 12)

        main = ttk.Frame(win, padding=15)
        main.pack(fill=tk.BOTH, expand=True)

        row0 = ttk.Frame(main)
        row0.pack(fill=tk.X, pady=5)
        ttk.Label(row0, text="保存文件夹:", font=default_font, foreground="white", width=12).pack(side=tk.LEFT)
        folder_var = tk.StringVar(value=cfg["save_folder"])
        entry_folder = ttk.Entry(row0, textvariable=folder_var, font=default_font)
        entry_folder.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        def browse_folder():
            folder = filedialog.askdirectory(title="选择保存文件夹")
            if folder:
                folder_var.set(folder)

        ttk.Button(row0, text="浏览", command=browse_folder).pack(side=tk.LEFT)

        row1 = ttk.Frame(main)
        row1.pack(fill=tk.X, pady=5)
        ttk.Label(row1, text="保存格式:", font=default_font, foreground="white", width=12).pack(side=tk.LEFT)
        format_var = tk.StringVar(value=cfg["format"])
        format_combo = ttk.Combobox(row1, textvariable=format_var, values=[".ts", ".mp4", ".mkv", ".mov"], width=10, font=default_font)
        format_combo.pack(side=tk.LEFT, padx=5)

        row2 = ttk.Frame(main)
        row2.pack(fill=tk.X, pady=5)
        ttk.Label(row2, text="文件名前缀:", font=default_font, foreground="white", width=12).pack(side=tk.LEFT)
        prefix_var = tk.StringVar(value=cfg["prefix"])
        ttk.Entry(row2, textvariable=prefix_var, font=default_font, width=25).pack(side=tk.LEFT, padx=5)

        ttk.Label(main, text="录制时自动追加时间戳，例如: 前缀_20260326_143022.ts",
                  font=("Helvetica", 10), foreground="white").pack(anchor=tk.W, pady=6)

        btn_frame = ttk.Frame(main)
        btn_frame.pack(pady=10)

        def save_settings():
            cfg["save_folder"] = folder_var.get().strip()
            cfg["format"] = format_var.get().strip()
            cfg["prefix"] = prefix_var.get().strip()
            if not cfg["save_folder"]:
                cfg["save_folder"] = os.path.expanduser("~/Downloads")
            if not cfg["format"].startswith("."):
                cfg["format"] = "." + cfg["format"]
            if not cfg["prefix"]:
                cfg["prefix"] = "record"
            self.save_config()
            win.destroy()
            self.status_label.config(text="设置已保存", foreground="#00AA00")

        ttk.Button(btn_frame, text="保存", command=save_settings, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="取消", command=win.destroy, width=10).pack(side=tk.LEFT, padx=5)

    # ---------- 关闭清理 ----------
    def on_closing(self):
        if self.is_recording:
            self._stop_recording_internal()
        if self.external_vlc_proc:
            try:
                self.external_vlc_proc.terminate()
            except:
                pass
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = StreamRecorder(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()
