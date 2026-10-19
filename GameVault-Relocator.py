"""
	GameVault-Relocator
	Copyright (C) 2026 ScriptedBits

	This program is free software: you can redistribute it and/or modify
	it under the terms of the GNU General Public License as published by
	the Free Software Foundation, either version 3 of the License, or
	(at your option) any later version.

	This program is distributed in the hope that it will be useful,
	but WITHOUT ANY WARRANTY; without even the implied warranty of
	MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
	GNU General Public License for more details.

	You should have received a copy of the GNU General Public License
	along with this program. If not, see <https://www.gnu.org/licenses/>.
"""
"""
   ===========================================================================================
						  GameVault-Relocator
   ===========================================================================================
	This script will allow you to move folders to a new drive or location and create a symlink
	from the source directory

	GitHub Repository: https://github.com/ScriptedBits/GameVault-Relocator
   
	Author: ScriptedBits
	License: GPL3

	For any support or issues, Please visit the github respository
	==========================================================================================
"""

import sys
import os
import re
import json
import shutil
import ctypes
import subprocess
import time
import platform
import logging
import requests
import tempfile
import traceback
import socket
from packaging import version
from datetime import datetime

from PyQt6.QtWidgets import (
	QApplication, QWidget, QVBoxLayout, QPushButton, QFileDialog, QLabel, 
	QMessageBox, QCheckBox, QProgressBar, QComboBox, QTextEdit, QSizePolicy, QDialog, QProgressDialog, QHBoxLayout, QInputDialog
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QPixmap, QGuiApplication

if platform.system() == "Windows":
	import win32file

APP_VERSION = "3.2.0"

def check_for_updates():
	try:
		logging.info("Checking for updates...")
		logging.info(f"Current version: {APP_VERSION}")
		api_url = "https://api.github.com/repos/ScriptedBits/GameVault-Relocator/releases/latest"
		response = requests.get(api_url)
		response.raise_for_status()

		release_data = response.json()
		latest_version = release_data["tag_name"].lstrip("v")
		release_date_str = release_data["published_at"]
		release_date = datetime.strptime(release_date_str, "%Y-%m-%dT%H:%M:%SZ")

		asset_url = None
		for asset in release_data.get("assets", []):
			if asset["name"].endswith(".exe"):
				asset_url = asset["browser_download_url"]
				break

		logging.info(f"Latest GitHub release version: {latest_version}")

		if version.parse(latest_version) > version.parse(APP_VERSION) and asset_url:
			logging.info(f"Update available: {APP_VERSION} → {latest_version}")
			if getattr(sys, 'frozen', False):
				app_version_date = datetime.fromtimestamp(os.path.getmtime(sys.executable))
			else:
				app_version_date = datetime.fromtimestamp(os.path.getmtime(__file__))
			days_between = (release_date - app_version_date).days

			reply = QMessageBox.question(
				None,
				"Update Available",
				f"A new version of GameVault-Relocator is available!\n\n"
				f"Current version: {APP_VERSION}\n"
				f"Latest version: {latest_version}\n"
				f"Released {days_between} days after your current version.\n\n"
				"Would you like to download and install the update now?",
				QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
			)

			if reply == QMessageBox.StandardButton.Yes:
				temp_dir = tempfile.gettempdir()
				new_exe_path = os.path.join(temp_dir, f"GameVault-Relocator-{latest_version}.exe")
				logging.info(f"Downloading update to temp path: {new_exe_path}")
				logging.info(f"Downloading from: {asset_url}")

				response = requests.get(asset_url, stream=True)
				response.raise_for_status()

				total_size = int(response.headers.get("content-length", 0))
				block_size = 1024 * 1024

				progress_dialog = QProgressDialog("Downloading update...", "Cancel", 0, 100)
				progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
				progress_dialog.setWindowTitle("Updating GameVault-Relocator")
				progress_dialog.setMinimumWidth(400)
				progress_dialog.setAutoClose(True)
				progress_dialog.show()

				downloaded = 0
				with open(new_exe_path, 'wb') as f:
					for chunk in response.iter_content(chunk_size=block_size):
						if chunk:
							f.write(chunk)
							downloaded += len(chunk)
							percent = int(downloaded * 100 / total_size)
							progress_dialog.setValue(percent)
							QApplication.processEvents()
							if progress_dialog.wasCanceled():
								logging.info("User cancelled update download.")
								QMessageBox.information(None, "Update Cancelled", "The update has been cancelled.")
								return

				logging.info("Download complete. Launching updater script.")
				run_updater_script(new_exe_path)

		elif not asset_url:
			logging.warning("Update found, but no .exe asset available.")
			QMessageBox.warning(None, "Update Check", "A new version is available but no .exe was found.")
		else:
			logging.info("No update available.")

	except requests.RequestException as e:
		logging.error(f"Update check failed: {e}")
		QMessageBox.warning(None, "Update Check Failed", f"An error occurred while checking for updates:\n{e}")
	except Exception as e:
		logging.exception("Unexpected error during update check.")
		QMessageBox.critical(None, "Update Error", f"Unexpected error:\n{str(e)}")

def download_and_replace_exe(asset_url, latest_version, parent=None):
	try:
		temp_dir = tempfile.gettempdir()
		new_exe_path = os.path.join(temp_dir, f"GameVault-Relocator-{latest_version}.exe")
		logging.info(f"Downloading update to: {new_exe_path}")

		response = requests.get(asset_url, stream=True)
		response.raise_for_status()

		total_size = int(response.headers.get("content-length", 0))
		block_size = 1024 * 1024

		progress_dialog = QProgressDialog("Downloading update...", "Cancel", 0, 100, parent)
		progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
		progress_dialog.setWindowTitle("Updating GameVault-Relocator")
		progress_dialog.setMinimumWidth(400)
		progress_dialog.show()

		downloaded = 0
		with open(new_exe_path, 'wb') as f:
			for chunk in response.iter_content(chunk_size=block_size):
				if chunk:
					f.write(chunk)
					downloaded += len(chunk)
					percent = int((downloaded * 100) / total_size) if total_size > 0 else 0
					progress_dialog.setValue(percent)
					QApplication.processEvents()
					if progress_dialog.wasCanceled():
						logging.info("User cancelled update download.")
						QMessageBox.information(parent, "Update Cancelled", "The update has been cancelled.")
						return

		logging.info("Download complete. Launching updater...")
		
		# Small delay before launching updater
		QTimer.singleShot(300, lambda: run_updater_script(new_exe_path))
		QApplication.quit()

	except Exception as e:
		logging.error(f"Download or install failed: {e}")
		QMessageBox.warning(parent, "Update Failed", f"Failed to download or install the update:\n{e}")

def run_updater_script(new_exe_path):
	current_exe = sys.executable
	updater_filename = "updater.exe"
	temp_dir = tempfile.gettempdir()
	extracted_updater_path = os.path.join(temp_dir, updater_filename)

	try:
		bundle_dir = getattr(sys, '_MEIPASS', os.path.dirname(__file__))
		bundled_updater_path = os.path.join(bundle_dir, updater_filename)

		if not os.path.exists(bundled_updater_path):
			raise FileNotFoundError(f"Missing bundled updater: {bundled_updater_path}")

		# Copy updater to temp directory
		shutil.copyfile(bundled_updater_path, extracted_updater_path)
		logging.info(f"Copied updater to: {extracted_updater_path}")

		# Launch updater with admin rights (it will request UAC if needed)
		log_msg = f"Launching updater with: {new_exe_path} -> {current_exe}"
		logging.info(log_msg)

		subprocess.Popen(
			[extracted_updater_path, new_exe_path, current_exe],
			shell=False,
			close_fds=True,
			creationflags=subprocess.CREATE_NEW_CONSOLE if IS_WINDOWS else 0
		)

		logging.info("Updater launched successfully. Exiting main application.")
		sys.exit(0)

	except Exception as e:
		logging.exception("Failed to launch updater.")
		QMessageBox.critical(
			None, 
			"Update Error", 
			f"Could not launch the updater:\n\n{str(e)}\n\n"
			"Please make sure updater.exe is included in the build."
		)

LOG_FILE = "GameVault-Relocator.log"
MAP_FILE_NAME = "GameVault-symlink-map.json"
logging.basicConfig(
	filename=LOG_FILE,
	level=logging.INFO,
	format="%(asctime)s - %(levelname)s - %(message)s"
)

def get_app_dir():
	if getattr(sys, "frozen", False):
		return os.path.dirname(sys.executable)
	return os.path.abspath(".")

def get_default_map_path():
	return os.path.join(get_app_dir(), MAP_FILE_NAME)

def normalize_path(path):
	if not path:
		return path
	path = path.strip().strip('"')
	if path.startswith("\\\\?\\") or path.startswith(r"\\?\\"):
		path = path[4:]
	return os.path.normpath(path)

def normalize_drive_letter(drive):
	"""Normalize user input like 'e', 'E:', 'E:\\' to 'E:'."""
	if not drive:
		return None
	text = str(drive).strip().upper().rstrip("\\/")
	if len(text) == 1 and text.isalpha():
		text = text + ":"
	if not re.match(r"^[A-Z]:$", text):
		return None
	return text

def remap_path(path, old_drive, new_drive):
	"""Replace the drive letter prefix of a path (Windows). Returns original path if no match."""
	if not path or not old_drive or not new_drive:
		return path
	old_drive = normalize_drive_letter(old_drive)
	new_drive = normalize_drive_letter(new_drive)
	if not old_drive or not new_drive:
		return path
	norm = normalize_path(path)
	if not IS_WINDOWS:
		return norm
	upper = norm.upper()
	# Match "E:" or "E:\" at the start
	if upper.startswith(old_drive + "\\") or upper == old_drive:
		return new_drive + norm[len(old_drive):]
	if upper.startswith(old_drive):
		# e.g. E:/something after mixed separators
		return new_drive + norm[len(old_drive):]
	return norm

def empty_link_map():
	try:
		machine = socket.gethostname()
	except Exception:
		machine = ""
	return {
		"version": 1,
		"app_version": APP_VERSION,
		"created": datetime.now().isoformat(timespec="seconds"),
		"updated": datetime.now().isoformat(timespec="seconds"),
		"machine": machine,
		"links": [],
	}

def load_link_map(path):
	if not path or not os.path.exists(path):
		return empty_link_map()
	try:
		with open(path, "r", encoding="utf-8") as f:
			data = json.load(f)
		if not isinstance(data, dict):
			return empty_link_map()
		data.setdefault("version", 1)
		data.setdefault("links", [])
		return data
	except Exception as e:
		logging.error(f"Failed to load symlink map {path}: {e}")
		raise

def save_link_map(data, path):
	data["updated"] = datetime.now().isoformat(timespec="seconds")
	data["app_version"] = APP_VERSION
	with open(path, "w", encoding="utf-8") as f:
		json.dump(data, f, indent=2)
	logging.info(f"Symlink map saved: {path} ({len(data.get('links', []))} entries)")

def upsert_link_entry(data, link_path, target_path, link_type="symlink"):
	link_path = normalize_path(link_path)
	target_path = normalize_path(target_path)
	links = data.setdefault("links", [])
	for entry in links:
		if normalize_path(entry.get("link", "")).lower() == link_path.lower():
			entry["target"] = target_path
			entry["type"] = link_type
			entry["updated"] = datetime.now().isoformat(timespec="seconds")
			return data
	links.append({
		"link": link_path,
		"target": target_path,
		"type": link_type,
		"created": datetime.now().isoformat(timespec="seconds"),
	})
	return data

def record_symlink(link_path, target_path, link_type="symlink"):
	"""Append/update a created symlink in the default map file."""
	try:
		path = get_default_map_path()
		data = load_link_map(path) if os.path.exists(path) else empty_link_map()
		upsert_link_entry(data, link_path, target_path, link_type)
		save_link_map(data, path)
	except Exception as e:
		logging.warning(f"Could not record symlink in map: {e}")


def parse_symlink_scan_text(text):
	"""Parse scanner output lines: 'link → target'."""
	links = []
	if not text:
		return links
	for raw in text.splitlines():
		line = raw.strip()
		if " → " not in line:
			continue
		left, right = line.split(" → ", 1)
		left = left.strip()
		right = right.strip()
		if not left or right.startswith("("):
			continue
		links.append({
			"link": normalize_path(left),
			"target": normalize_path(right),
			"type": "symlink",
		})
	return links

def path_is_symlink_or_junction(path):
	try:
		if os.path.islink(path):
			return True
	except Exception:
		pass
	if IS_WINDOWS:
		try:
			attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
			FILE_ATTRIBUTE_REPARSE_POINT = 0x400
			if attrs != -1 and (attrs & FILE_ATTRIBUTE_REPARSE_POINT):
				return True
		except Exception:
			pass
	return False

def create_directory_symlink(link_path, target_path):
	os.makedirs(os.path.dirname(link_path) or ".", exist_ok=True)
	if IS_WINDOWS:
		cmd = f'mklink /D "{link_path}" "{target_path}"'
	else:
		cmd = f'ln -s "{target_path}" "{link_path}"'
	result = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
	if result.returncode != 0:
		raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "symlink command failed")
	return True

IS_WINDOWS = platform.system() == "Windows"
IS_LINUX = platform.system() == "Linux"
IS_MAC = platform.system() == "Darwin"

def is_admin():
	if IS_WINDOWS:
		try:
			return ctypes.windll.shell32.IsUserAnAdmin()
		except Exception as e:
			logging.error(f"Error checking admin privileges: {e}")
			return False
	else:
		return os.geteuid() == 0

if not is_admin():
	try:
		if IS_WINDOWS:
			script = sys.executable
			params = " ".join(f'"{arg}"' for arg in sys.argv)
			ctypes.windll.shell32.ShellExecuteW(None, "runas", script, params, None, 1)
		else:
			script = sys.argv[0]
			params = " ".join(f'"{arg}"' for arg in sys.argv[1:])
			subprocess.run(["sudo", sys.executable, script] + sys.argv[1:], check=True)

	except Exception as e:
		sys.exit(f"Failed to elevate to admin/root: {str(e)}")

	sys.exit()

def get_robocopy_thread_count():
	try:
		return min(os.cpu_count() or 4, 32)
	except:
		return 4

def get_available_drives(exclude_scan=False):
	drives = [] if exclude_scan else ["Scan drive"]
	
	if IS_WINDOWS:
		for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
			drive = f"{letter}:/"
			try:
				drive_type = win32file.GetDriveType(drive)
				if os.path.exists(drive):
					if drive_type == win32file.DRIVE_REMOTE:
						drives.append(f"{drive} (Network)")
					elif drive_type == win32file.DRIVE_FIXED:
						drives.append(drive)
					else:
						drives.append(drive)
			except Exception as e:
				logging.warning(f"Skipping drive {drive}: {e}")
	else:
		try:
			import psutil
			partitions = psutil.disk_partitions(all=False)
			for p in partitions:
				if os.path.ismount(p.mountpoint) and p.fstype:
					drives.append(p.mountpoint)
		except Exception as e:
			logging.warning(f"Fallback: Could not list drives with psutil: {e}")
			for base in ["/mnt", "/media", "/Volumes"]:
				if os.path.exists(base):
					for item in os.listdir(base):
						full_path = os.path.join(base, item)
						if os.path.ismount(full_path):
							drives.append(full_path)
	return drives

class MoveThread(QThread):
	progress = pyqtSignal(int)
	finished = pyqtSignal(str)
	progress_summary = pyqtSignal(str)

	def __init__(self, source, destination, use_robocopy, preview_mode=False, 
				 total_files=0, total_bytes=0):
		super().__init__()
		self.source = source
		self.destination = destination
		self.use_robocopy = use_robocopy
		self.preview_mode = preview_mode
		self.total_files = total_files
		self.total_bytes = total_bytes
		self._stop_requested = False
		self.robocopy_process = None
		self.rsync_process = None

	def count_total_files(self, path):
		"""Fallback if total_files was not provided"""
		if hasattr(self, 'total_files') and self.total_files > 0:
			return self.total_files
		total_files = sum(len(files) for _, _, files in os.walk(path))
		return total_files

	def move_with_retries(self, src, dest, retries=5, delay=2):
		for attempt in range(1, retries + 1):
			try:
				shutil.move(src, dest)
				logging.info(f"Moved: {src} -> {dest}")
				return True
			except PermissionError:
				logging.warning(f"Attempt {attempt}: File in use - {src}")
				time.sleep(delay)
			except Exception as e:
				logging.error(f"Error moving file {src}: {e}")
				return False
		return False

	def remove_empty_dirs(self, path, retries=3, delay=2):
		for attempt in range(1, retries + 1):
			try:
				for root, dirs, _ in os.walk(path, topdown=False):
					for dir in dirs:
						dir_path = os.path.join(root, dir)
						if not os.listdir(dir_path):
							os.rmdir(dir_path)
							logging.info(f"Removed empty dir: {dir_path}")
				return True
			except Exception as e:
				logging.warning(f"Attempt {attempt}: Failed to remove empty dirs in {path}: {e}")
				time.sleep(delay)
		logging.error(f"Final attempt failed: Could not remove {path}")
		return False

	def run(self):
		try:
			# Use pre-counted value if available
			if self.total_files > 0:
				total_files = self.total_files
			else:
				total_files = self.count_total_files(self.source)

			if total_files == 0:
				self.progress.emit(100)
				self.finished.emit("No files found in source directory.")
				return

			moved_files = 0
			moved_bytes = 0
			start_time = time.time()
			log_file = None

			if getattr(sys, 'frozen', False):
				log_dir = os.path.dirname(sys.executable)
			else:
				log_dir = os.path.abspath(".")

			os.makedirs(log_dir, exist_ok=True)
			timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

			if self.preview_mode:
				total_files = self.total_files if self.total_files > 0 else 0
				total_size_gb = self.total_bytes / (1024 ** 3) if getattr(self, 'total_bytes', 0) > 0 else 0
				
				logging.info(f"Preview mode - Using total_bytes = {self.total_bytes:,} → {total_size_gb:.2f} GB")

				self.finished.emit(
					f"[PREVIEW MODE - No files were moved]\n\n"
					f"Would move {total_files:,} files from:\n"
					f"{self.source}\n"
					f"to\n"
					f"{self.destination}\n\n"
					f"Total size: {total_size_gb:.2f} GB"
				)
				return

			# ====================== ROBOCOPY (Primary Path) ======================
			if IS_WINDOWS and self.use_robocopy:
				log_file = os.path.join(log_dir, f"robocopy_{timestamp}.log")
				thread_count = get_robocopy_thread_count()
				logging.info(f"Using Robocopy with {thread_count} threads")

				robocopy_command = [
					"robocopy", self.source, self.destination,
					"/E", "/MOVE", "/NP", "/R:3", "/W:2",
					f"/MT:{thread_count}",
					f"/LOG:{log_file}"
				]

				si = subprocess.STARTUPINFO()
				si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
				si.wShowWindow = subprocess.SW_HIDE

				self.robocopy_process = subprocess.Popen(
					robocopy_command,
					stdout=subprocess.DEVNULL,
					stderr=subprocess.DEVNULL,
					startupinfo=si
				)

				time.sleep(1.0)

				while self.robocopy_process.poll() is None:
					if self._stop_requested:
						self.robocopy_process.terminate()
						self.finished.emit("Transfer canceled by user.")
						return

					moved_files = 0
					try:
						if os.path.exists(log_file):
							with open(log_file, "r", encoding="mbcs", errors="replace") as f:
								content = f.read()
								moved_files = content.count("New File")
					except Exception:
						pass

					progress = min(99, int((moved_files / total_files) * 100)) if total_files > 0 else 0
					
					# Show remaining size
					remaining_gb = ((total_files - moved_files) / total_files * self.total_bytes) / (1024**3) if total_files > 0 else 0

					self.progress.emit(progress)
					self.progress_summary.emit(
						f"Remaining: {total_files - moved_files:,} files | {remaining_gb:.2f} GB"
					)

					time.sleep(0.7)

				self.robocopy_process.wait()
				time.sleep(0.5)	 # Give Robocopy time to finish writing the log

				if self._stop_requested:
					self.finished.emit("Transfer canceled by user.")
					return

				# Clean up source if empty (Robocopy specific)
				if os.path.exists(self.source):
					try:
						remaining = any(os.path.isfile(os.path.join(r, f)) 
										for r, _, fs in os.walk(self.source) for f in fs)
						if not remaining:
							os.system(f'rmdir /S /Q "{self.source}"')
							logging.info(f"Source directory removed: {self.source}")
					except Exception as e:
						logging.warning(f"Could not remove source: {e}")

			# ====================== NATIVE PYTHON MOVE (Fallback) ======================
			else:
				log_file = os.path.join(log_dir, f"move_{timestamp}.log")
				moved_files = 0
				moved_bytes = 0

				for root, dirs, files in os.walk(self.source, topdown=False):
					if self._stop_requested:
						self.finished.emit("Transfer canceled by user.")
						return

					for file in files:
						src_file = os.path.join(root, file)
						dest_file = src_file.replace(self.source, self.destination, 1)
						os.makedirs(os.path.dirname(dest_file), exist_ok=True)

						try:
							file_size = os.path.getsize(src_file) if os.path.exists(src_file) else 0
							if self.move_with_retries(src_file, dest_file):
								moved_files += 1
								moved_bytes += file_size
						except Exception as e:
							logging.error(f"Error moving {src_file}: {e}")

						progress = int((moved_files / total_files) * 100)
						remaining_gb = (self.total_bytes - moved_bytes) / (1024**3)

						self.progress_summary.emit(
							f"Remaining: {total_files - moved_files:,} files | {remaining_gb:.2f} GB"
						)
						self.progress.emit(progress)

				if not self.remove_empty_dirs(self.source):
					logging.error(f"Could not remove empty directories in {self.source}")

			# ====================== FINAL SUMMARY ======================
			elapsed_time = time.time() - start_time

			# Improved final file count for Robocopy
			if IS_WINDOWS and self.use_robocopy and log_file and os.path.exists(log_file):
				try:
					with open(log_file, "r", encoding="mbcs", errors="replace") as f:
						content = f.read()
					moved_files = content.count("New File")
				except Exception:
					moved_files = moved_files  # fallback to what we have

			# Calculate accurate total size from destination
			try:
				total_bytes_moved = sum(
					os.path.getsize(os.path.join(root, f))
					for root, _, files in os.walk(self.destination)
					for f in files
				)
			except Exception:
				total_bytes_moved = 0

			moved_gb = total_bytes_moved / (1024 ** 3)

			self.progress.emit(100)

			# Nice final message
			if moved_files == total_files:
				status_msg = "All files successfully transferred ✅"
			else:
				status_msg = f"Files moved: {moved_files} / {total_files}"

			self.finished.emit(
				f"Move completed successfully to:\n{self.destination}\n\n"
				f"{status_msg}\n"
				f"Total size  : {moved_gb:.2f} GB\n"
				f"Time taken  : {elapsed_time:.2f} seconds\n"
				f"Log file	  : {log_file}"
			)

		except Exception as e:
			logging.exception("Error in MoveThread.run()")
			self.finished.emit(f"Unexpected error during transfer:\n{str(e)}")
			
	def stop(self):
		self._stop_requested = True
		if self.robocopy_process and self.robocopy_process.poll() is None:
			self.robocopy_process.terminate()
		if self.rsync_process and self.rsync_process.poll() is None:
			self.rsync_process.terminate()

class CountFilesThread(QThread):
	progress = pyqtSignal(str)
	finished = pyqtSignal(int, float)	# total_files, total_gb

	def __init__(self, path):
		super().__init__()
		self.path = path

	def run(self):
		total_files = 0
		total_bytes = 0
		last_update_time = time.time()

		skip_dirs = {'$recycle.bin', 'system volume information', 'windowsapps', 
					'temporary internet files', 'inetcache'}

		try:
			logging.info(f"Starting count on: {self.path}")

			for root, dirs, files in os.walk(self.path, followlinks=False, topdown=True):
				dirs[:] = [d for d in dirs if d.lower() not in skip_dirs]

				for file in files:
					total_files += 1
					filepath = os.path.join(root, file)
					try:
						total_bytes += os.path.getsize(filepath)
					except:
						pass

					# Live progress
					current_time = time.time()
					if (total_files < 10000) or (current_time - last_update_time > 0.25):
						size_gb = total_bytes / (1024 ** 3)
						self.progress.emit(f"Counting... {total_files:,} files ({size_gb:.2f} GB)")
						last_update_time = current_time
						time.sleep(0.005)

			final_gb = total_bytes / (1024 ** 3)
			logging.info(f"Counting finished - Files: {total_files:,} | Size: {final_gb:.2f} GB")

			self.progress.emit(f"✅ Complete — {total_files:,} files ({final_gb:.2f} GB)")

		except Exception as e:
			logging.error(f"Critical counting error: {e}")
			self.progress.emit("Counting interrupted due to error.")

		self.finished.emit(total_files, final_gb)

class SymlinkCheckerThread(QThread):
	progress = pyqtSignal(str)
	status = pyqtSignal(str)
	finished = pyqtSignal(str)

	def __init__(self, path):
		super().__init__()
		self.path = path
		self.excluded_dirs = {
			# Legacy / compatibility junctions
			'documents and settings', 'all users', 'default user',
			'application data', 'local settings', 'my documents',
			'nethood', 'printhood', 'recent', 'sendto', 'start menu', 'templates',

			# AppData legacy redirects
			'appdata/local/application data',
			'appdata/local/history',
			'appdata/local/temporary internet files',
			'appdata/local/microsoft/windows/inetcache',
			'appdata/local/microsoft/windows/inetcookies',

			# Shell folder redirects
			'my music', 'my pictures', 'my videos',

			# ProgramData public folders
			'programdata/desktop',
			'programdata/documents',

			# Internet Explorer / legacy
			'cookies',
			'content.ie5',
			'low/content.ie5',

			# Office / ClickToRun
			'clicktorun',
			'vfs/programfiles',
			'vfs/programfilescommonx64',
			'vfs/programfilesx86',
			'appvisvsubsystems',
			'c2r32.dll',
			'c2r64.dll',

			# NVIDIA
			'nvcontainer/plugins',

			# System protected
			'$recycle.bin',
			'system volume information',

			# WindowsApps
			'windowsapps',

			# Unix-like
			'proc', 'sys', 'dev', 'tmp',

			# New additions for remaining noise
			'nethood',
			'printhood',
			
			'temporary internet files',
			'inetcache',  # broader catch for INetCache redirects
		}
	def run(self):
		try:
			output_lines = []
			logging.info(f"Starting symlink scan on path: {self.path}")

			if IS_WINDOWS:
				path_clean = self.path.rstrip('\\/')
				path_quoted = f'"{path_clean}\\"'
				cmd = f'dir {path_quoted} /AL /S /B'
				process = subprocess.Popen(
					cmd,
					shell=True,
					stdout=subprocess.PIPE,
					stderr=subprocess.PIPE,
					text=True,
					encoding='utf-8',
					errors='ignore'
				)

				for line in process.stdout:
					line = line.strip()
					if not line:
						continue

					# Normalize line: lowercase + forward slashes + no trailing slash
					norm_line = line.lower().replace('\\', '/').rstrip('/')

					# Normalize exclusions on-the-fly and check
					if any(
						excl.lower().replace('\\', '/') in norm_line
						for excl in self.excluded_dirs
					):
						continue

					# Skip WindowsApps
					if '/microsoft/windowsapps' in norm_line:
						continue

					# Build info
					symlink_info = f"{line} → (processing error)"

					try:
						target = os.readlink(line)
						if target.startswith(r"\\?\\") or target.startswith("\\\\?\\"):
							target = target[4:]
						symlink_info = f"{line} → {target}"
					except ValueError:
						symlink_info = f"{line} → (Windows junction or reparse point)"
					except OSError as e:
						symlink_info = f"{line} → (broken or inaccessible: {e})"
					except Exception as e:
						symlink_info = f"{line} → (unexpected error: {str(e)})"

					# Deduplicate + log + update UI **only if new**
					if symlink_info not in output_lines:
						output_lines.append(symlink_info)
						logging.info(f"Found symlink: {symlink_info}")
						self.progress.emit("\n".join(output_lines))

				stderr = process.stderr.read()
				process.wait()

				if process.returncode != 0:
					stderr_clean = stderr.strip()
					if "File Not Found" in stderr_clean or not stderr_clean:
						logging.info("No symlinks or junctions found on this drive.")
						self.finished.emit("No symlinks or junctions found.")
						return
					else:
						logging.error(f"Symlink scan error (exit code {process.returncode}): {stderr_clean}")
						self.finished.emit(f"Error scanning symlinks:\n\n{stderr_clean}")
						return

			# Fallback
			if output_lines:
				result = "\n".join(output_lines) or "No symlinks or junctions found."
				self.finished.emit(result)
				return

			logging.info("No results from system command — falling back to Python os.walk scan")
			for root, dirs, files in os.walk(self.path, followlinks=False, topdown=True):
				if any(excluded_dir.lower() in root.lower() for excluded_dir in self.excluded_dirs):
					continue

			result = "\n".join(output_lines) or "No symlinks or junctions found."
			self.finished.emit(result)

		except Exception as e:
			error_msg = f"Unexpected error in symlink checker: {str(e)}\n{traceback.format_exc()}"
			logging.error(error_msg)
			self.finished.emit(f"Error during scan:\n{str(e)}")

	def stop(self):
		self._stop_requested = True
		self.terminate()

class RestoreLinksThread(QThread):
	progress = pyqtSignal(str)
	finished = pyqtSignal(str)

	def __init__(self, entries, old_drive=None, new_drive=None,
				 remap_links=True, remap_targets=True):
		super().__init__()
		self.entries = entries
		self.old_drive = old_drive
		self.new_drive = new_drive
		self.remap_links = remap_links
		self.remap_targets = remap_targets
		self._stop_requested = False

	def run(self):
		created = 0
		skipped = 0
		failed = 0
		details = []

		try:
			total = len(self.entries)
			for i, entry in enumerate(self.entries, start=1):
				if self._stop_requested:
					self.finished.emit("Restore canceled by user.")
					return

				raw_link = entry.get("link", "")
				raw_target = entry.get("target", "")
				if self.old_drive and self.new_drive:
					link_path = remap_path(raw_link, self.old_drive, self.new_drive) if self.remap_links else normalize_path(raw_link)
					target_path = remap_path(raw_target, self.old_drive, self.new_drive) if self.remap_targets else normalize_path(raw_target)
				else:
					link_path = normalize_path(raw_link)
					target_path = normalize_path(raw_target)

				self.progress.emit(f"[{i}/{total}] {link_path}")

				if not link_path or not target_path:
					failed += 1
					details.append(f"FAIL  missing path in map entry: {entry}")
					continue

				if not os.path.exists(target_path):
					failed += 1
					details.append(f"FAIL  target missing:\n  {link_path} → {target_path}")
					continue

				if os.path.lexists(link_path):
					already_ok = False
					try:
						if path_is_symlink_or_junction(link_path):
							current = normalize_path(os.readlink(link_path))
							if current.startswith("\\\\?\\"):
								current = current[4:]
							if normalize_path(current).lower() == normalize_path(target_path).lower():
								already_ok = True
					except Exception:
						already_ok = False

					if already_ok:
						skipped += 1
						details.append(f"SKIP  already correct: {link_path}")
						continue

					if path_is_symlink_or_junction(link_path):
						try:
							os.unlink(link_path)
						except Exception as e:
							failed += 1
							details.append(f"FAIL  could not replace broken link {link_path}: {e}")
							continue
					else:
						skipped += 1
						details.append(
							f"SKIP  real folder/file already exists (not replaced):\n  {link_path}"
						)
						continue

				try:
					create_directory_symlink(link_path, target_path)
					created += 1
					details.append(f"OK    {link_path} → {target_path}")
					logging.info(f"Restored symlink: {link_path} → {target_path}")
				except Exception as e:
					failed += 1
					details.append(f"FAIL  {link_path}: {e}")
					logging.error(f"Restore failed for {link_path}: {e}")

			summary = (
				f"Restore complete.\n\n"
				f"Created : {created}\n"
				f"Skipped : {skipped}\n"
				f"Failed  : {failed}\n\n"
				+ "\n".join(details)
			)
			self.finished.emit(summary)
		except Exception as e:
			self.finished.emit(f"Unexpected error during restore:\n{e}\n{traceback.format_exc()}")

	def stop(self):
		self._stop_requested = True

class SymlinkMoverApp(QWidget):
	def __init__(self):
		super().__init__()
		self.base_symlink_instruction = (
			"Select a drive/folder and click <b>Check for Symlinks</b> to scan."
		)
		self.transfer_canceled = False
		self.source_path = None
		self.destination_path = None

		self.setWindowTitle(f"GameVault-Relocator v{APP_VERSION}")
		self.setGeometry(100, 100, 780, 700)
		self.center_window()

		self.setStyleSheet(self.get_dark_theme())
		main_layout = QVBoxLayout()
		main_layout.setSpacing(12)
		main_layout.setContentsMargins(15, 15, 15, 15)

		# PATH SELECTION
		paths_group = QVBoxLayout()
		paths_group.setSpacing(8)

		self.source_label = QLabel("Source Directory: <span style='color:#888;'>Not Selected</span>")
		self.destination_label = QLabel("Destination: <span style='color:#888;'>Not Selected</span>")
		self.source_label.setWordWrap(True)
		self.destination_label.setWordWrap(True)

		paths_group.addWidget(self.source_label)
		paths_group.addWidget(self.destination_label)

		btn_layout = QHBoxLayout()
		btn_layout.setSpacing(10)

		self.select_source_btn = QPushButton("📁 Select Source Directory")
		self.select_source_btn.setMinimumHeight(36)
		self.select_source_btn.clicked.connect(self.select_source)

		self.select_destination_btn = QPushButton("📁 Select Destination")
		self.select_destination_btn.setMinimumHeight(36)
		self.select_destination_btn.clicked.connect(self.select_destination)

		btn_layout.addWidget(self.select_source_btn)
		btn_layout.addWidget(self.select_destination_btn)

		paths_group.addLayout(btn_layout)
		main_layout.addLayout(paths_group)		  # ← source + buttons are here

		# DESTINATION OPTIONS
		# Drive selector (shown when Preserve is checked)
		self.drive_label = QLabel("Destination Drive / Root:")
		main_layout.addWidget(self.drive_label)

		self.drive_combo = QComboBox()
		self.drive_combo.addItems(get_available_drives(exclude_scan=True))
		self.drive_combo.currentTextChanged.connect(self.on_drive_selected)
		main_layout.addWidget(self.drive_combo)

		self.preserve_structure_cb = QCheckBox("Preserve original folder structure")
		self.preserve_structure_cb.setChecked(True)
		self.preserve_structure_cb.stateChanged.connect(self.toggle_destination_selector)
		main_layout.addWidget(self.preserve_structure_cb)

		# Spacer for separation
		main_layout.addSpacing(10)

		# OPTIONS 
		options_layout = QHBoxLayout()
		options_layout.setSpacing(15)

		if IS_WINDOWS:
			self.use_robocopy_checkbox = QCheckBox("Use Robocopy (faster on Windows)")
			self.use_robocopy_checkbox.setChecked(True)
			options_layout.addWidget(self.use_robocopy_checkbox)

		self.preview_checkbox = QCheckBox("Preview Only (Dry Run)")
		self.preview_checkbox.stateChanged.connect(self.update_button_states)
		options_layout.addWidget(self.preview_checkbox)

		main_layout.addLayout(options_layout)

		# ACTION BUTTONS
		action_layout = QHBoxLayout()
		action_layout.setSpacing(12)

		self.start_btn = QPushButton("🚀 Start Move + Create Symlink")
		self.start_btn.setMinimumHeight(42)
		self.start_btn.setStyleSheet(
			"QPushButton { background-color: #28a745; font-weight: bold; font-size: 11pt; }"
			"QPushButton:hover { background-color: #218838; }"
		)
		self.start_btn.clicked.connect(self.start_process)

		self.symlink_only_btn = QPushButton("🔗 Create Symlink Only")
		self.symlink_only_btn.setMinimumHeight(42)
		self.symlink_only_btn.setStyleSheet("""
			QPushButton {
				background-color: #1e3a8a;
				color: white;
				font-weight: bold;
				border: none;
				padding: 8px;
			}
			QPushButton:hover {
				background-color: #1d4ed8;
			}
			QPushButton:pressed {
				background-color: #1e40af;
			}
		""")
		
		self.symlink_only_btn.clicked.connect(self.create_symlink_only)

		action_layout.addWidget(self.start_btn, stretch=1)
		action_layout.addWidget(self.symlink_only_btn, stretch=1)

		main_layout.addLayout(action_layout)

		self.stop_btn = QPushButton("⏹️ Cancel Transfer")
		self.stop_btn.setMinimumHeight(36)
		self.stop_btn.setStyleSheet(
			"QPushButton { background-color: #dc3545; font-weight: bold; }"
			"QPushButton:hover { background-color: #c82333; }"
		)
		self.stop_btn.clicked.connect(self.cancel_transfer)
		self.stop_btn.hide()
		main_layout.addWidget(self.stop_btn)

		# Progress
		self.progress_bar = QProgressBar()
		self.progress_bar.setMinimumHeight(20)
		self.progress_bar.setTextVisible(True)
		main_layout.addWidget(self.progress_bar)

		self.progress_summary_label = QLabel("")
		self.progress_summary_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
		main_layout.addWidget(self.progress_summary_label)

		# SYMLINK SCANNER SECTION
		main_layout.addSpacing(15)
		main_layout.addWidget(QLabel("<b>Symlink Scanner</b>"))

		scan_layout = QHBoxLayout()
		
		self.drive_selection = QComboBox()
		self.drive_selection.addItems(["Scan Specific Folder..."] + get_available_drives(exclude_scan=True))
		scan_layout.addWidget(self.drive_selection, stretch=1)

		self.check_symlinks_btn = QPushButton("🔍 Scan for Symlinks")
		self.check_symlinks_btn.setMinimumHeight(36)
		self.check_symlinks_btn.clicked.connect(self.start_symlink_check)
		scan_layout.addWidget(self.check_symlinks_btn)

		main_layout.addLayout(scan_layout)

		self.symlink_instruction = QLabel(self.base_symlink_instruction)
		self.symlink_instruction.setTextFormat(Qt.TextFormat.RichText)
		self.symlink_instruction.setWordWrap(True)
		main_layout.addWidget(self.symlink_instruction)

		self.scan_progress = QProgressBar()
		self.scan_progress.setRange(0, 0)		   # Indeterminate (spinning)
		self.scan_progress.setMaximumHeight(8)
		self.scan_progress.hide()
		main_layout.addWidget(self.scan_progress)

		self.symlink_results = QTextEdit()
		self.symlink_results.setReadOnly(True)
		self.symlink_results.setMaximumHeight(160)
		main_layout.addWidget(self.symlink_results)

		map_layout = QHBoxLayout()
		map_layout.setSpacing(10)

		self.backup_map_btn = QPushButton("💾 Backup Symlink Map")
		self.backup_map_btn.setMinimumHeight(36)
		self.backup_map_btn.setToolTip(
			"Save scanned links (or the auto-recorded map) to a JSON file you can restore later."
		)
		self.backup_map_btn.clicked.connect(self.backup_symlink_map)

		self.restore_map_btn = QPushButton("♻️ Restore Symlinks")
		self.restore_map_btn.setMinimumHeight(36)
		self.restore_map_btn.setToolTip(
			"Recreate symlinks from a previously saved map. Does not delete real folders."
		)
		self.restore_map_btn.clicked.connect(self.restore_symlink_map)

		map_layout.addWidget(self.backup_map_btn)
		map_layout.addWidget(self.restore_map_btn)
		main_layout.addLayout(map_layout)

		# BOTTOM BUTTONS
		bottom_layout = QHBoxLayout()
		bottom_layout.setSpacing(10)

		self.info_btn = QPushButton("ℹ️ Info")
		self.help_btn = QPushButton("❓ Help")
		self.view_log_btn = QPushButton("📋 View Log")
		self.exit_btn = QPushButton("Exit")

		for btn in (self.info_btn, self.help_btn, self.view_log_btn, self.exit_btn):
			btn.setMinimumHeight(34)
			bottom_layout.addWidget(btn)

		self.info_btn.clicked.connect(self.show_info_popup)
		self.help_btn.clicked.connect(self.show_help_popup)
		self.view_log_btn.clicked.connect(self.show_log_viewer)
		self.exit_btn.clicked.connect(self.safe_exit)
		
		main_layout.addLayout(bottom_layout)

		self.setLayout(main_layout)

		self.update_destination_label()
		self.toggle_destination_selector(Qt.CheckState.Checked.value)
		
		# Initialize button states
		self.update_button_states(self.preview_checkbox.checkState())

	def safe_exit(self):
		"""Clean shutdown"""
		self.close()   # This will trigger closeEvent

	def update_button_states(self, state=None):
		"""Update Start and Symlink Only buttons based on Preview mode"""
		if state is None:
			state = self.preview_checkbox.checkState()
		
		is_preview = (state == Qt.CheckState.Checked.value)

		# Update Start Move button
		if is_preview:
			self.start_btn.setText("🔍 Preview Move Only")
			self.start_btn.setStyleSheet(
				"QPushButton { background-color: #ff9800; color: white; font-weight: bold; font-size: 11pt; }"
				"QPushButton:hover { background-color: #f57c00; }"
			)
		else:
			self.start_btn.setText("🚀 Start Move + Create Symlink")
			self.start_btn.setStyleSheet(
				"QPushButton { background-color: #28a745; color: white; font-weight: bold; font-size: 11pt; }"
				"QPushButton:hover { background-color: #218838; }"
			)

		# Update Create Symlink Only button
		self.symlink_only_btn.setEnabled(not is_preview)
		if is_preview:
			self.symlink_only_btn.setText("🔗 Create Symlink Only (Disabled in Preview)")
			self.symlink_only_btn.setToolTip("Create Symlink Only is disabled while Preview mode is active")
		else:
			self.symlink_only_btn.setText("🔗 Create Symlink Only")
			self.symlink_only_btn.setToolTip("")

	def toggle_destination_selector(self, state):
		preserve = (state == Qt.CheckState.Checked.value)

		# Show drive selector + label only when "Preserve" is checked
		self.drive_label.setVisible(preserve)
		self.drive_combo.setVisible(preserve)

		# Show "Select Destination" button only when Preserve is UNchecked
		self.select_destination_btn.setVisible(not preserve)

		if preserve:
			self.select_destination_btn.setText("Select Destination Root / Drive")
			# Auto-select first drive if nothing is set yet
			if self.drive_combo.count() > 0 and not getattr(self, 'destination_path', None):
				self.on_drive_selected(self.drive_combo.currentText())
		else:
			self.select_destination_btn.setText("Select Exact Destination Folder")
			self.destination_label.setText("Exact Destination Folder: Not Selected")

	def on_drive_selected(self, text):
		if self.preserve_structure_cb.isChecked():
			parts = text.split()
			drive_path = parts[0].rstrip("()")
			if drive_path.endswith(":"):
				drive_path += "/"
			self.destination_path = drive_path
			self.destination_label.setText(f"Destination Root: {drive_path}")

	def update_destination_label(self):
		if self.preserve_structure_cb.isChecked():
			self.destination_label.setText("Destination Root: Not Selected")
		else:
			self.destination_label.setText("Exact Destination Folder: Not Selected")

	def select_destination(self):
		folder = QFileDialog.getExistingDirectory(
			self,
			"Select Exact Destination Folder",
			"",
			QFileDialog.Option.ShowDirsOnly | QFileDialog.Option.DontResolveSymlinks
		)
		if folder:
			self.destination_path = folder
			self.destination_label.setText(f"Exact Destination: {folder}")

	def select_source(self):
		folder = QFileDialog.getExistingDirectory(self, "Select Source Directory")
		if folder:
			self.source_path = folder
			self.source_label.setText(f"Source Directory: {folder}")

	def start_process(self):
		if not self.source_path or not self.destination_path:
			QMessageBox.warning(self, "Error", "Please select both source and destination.")
			return

		# Disable UI elements during preparation
		self.start_btn.setEnabled(False)
		self.select_source_btn.setEnabled(False)
		self.select_destination_btn.setEnabled(False)
		self.preview_checkbox.setEnabled(False)

		# Show counting the dialog immediately
		self.count_dialog = QProgressDialog(
			"Scanning directory for files...\nThis may take a while on large folders.", 
			"Cancel", 
			0, 0, self
		)
		self.count_dialog.setWindowTitle("Preparing Move")
		self.count_dialog.setWindowModality(Qt.WindowModality.WindowModal)
		self.count_dialog.setMinimumWidth(450)
		self.count_dialog.show()

		# Start counting in the background thread
		self.count_thread = CountFilesThread(self.source_path)
		self.count_thread.progress.connect(self.count_dialog.setLabelText)
		self.count_thread.finished.connect(self.on_count_finished)
		self.count_thread.start()

	def on_count_finished(self, total_files, total_gb):
		self.count_dialog.close()
		
		# Re-enable the buttons
		self.reset_buttons_after_prepare()

		if total_files == 0:
			QMessageBox.warning(self, "Empty Folder", "No files found in source directory.")
			return

		# Space check
		try:
			_, _, free = shutil.disk_usage(self.destination_path)
			if free < (total_gb * (1024 ** 3)):
				QMessageBox.critical(self, "Insufficient Space",
					f"Destination drive has insufficient space.\n\n"
					f"Source: ~{total_gb:.2f} GB\n"
					f"Free: {free / (1024**3):.2f} GB")
				return
		except Exception as e:
			logging.warning(f"Space check failed: {e}")

		# Proceed
		self.start_actual_move(total_files, total_gb)

	def start_actual_move(self, total_files, total_gb):
		"""Start the actual file move (or preview) after counting"""
		source_basename = os.path.basename(self.source_path)
		
		if self.preserve_structure_cb.isChecked():
			source_rel = os.path.splitdrive(self.source_path)[1].lstrip(os.sep)
			destination_final_path = os.path.join(self.destination_path, source_rel)
		else:
			destination_final_path = os.path.join(self.destination_path, source_basename)

		# Only create destination folder if NOT in preview mode
		if not self.preview_checkbox.isChecked():
			os.makedirs(destination_final_path, exist_ok=True)

		self.progress_bar.setValue(0)
		
		logging.info(f"Passing to MoveThread - Files: {total_files:,} | GB: {total_gb:.2f}")

		self.worker = MoveThread(
			self.source_path,
			destination_final_path,
			self.use_robocopy_checkbox.isChecked() if IS_WINDOWS else False,
			self.preview_checkbox.isChecked(),
			total_files=total_files,
			total_bytes=int(total_gb * (1024 ** 3))	  # Convert GB back to bytes
		)

		self.worker.progress.connect(self.progress_bar.setValue)
		self.worker.finished.connect(self.on_move_finished)
		self.worker.progress_summary.connect(self.progress_summary_label.setText)

		self.worker.start()
		self.stop_btn.show()
		self.stop_btn.setEnabled(True)
		self.preview_checkbox.setEnabled(False)
		
	def reset_buttons_after_prepare(self):
		self.start_btn.setEnabled(True)
		self.select_source_btn.setEnabled(True)
		self.select_destination_btn.setEnabled(True)
		self.preview_checkbox.setEnabled(True)
		
	def closeEvent(self, event):
		"""Clean up all background threads when closing the application"""
		
		# Stop Symlink Checker Thread
		if hasattr(self, 'worker') and isinstance(self.worker, SymlinkCheckerThread):
			if self.worker.isRunning():
				try:
					self.worker.terminate()
					self.worker.wait(1500)
				except:
					pass

		# Stop CountFilesThread
		if hasattr(self, 'count_thread') and self.count_thread.isRunning():
			try:
				self.count_thread.terminate()
				self.count_thread.wait(1000)
			except:
				pass

		# Stop MoveThread
		if hasattr(self, 'worker') and isinstance(self.worker, MoveThread):
			if self.worker.isRunning():
				try:
					self.worker.stop()
					self.worker.wait(2500)
				except:
					pass

		# Stop RestoreLinksThread
		if hasattr(self, 'restore_thread') and self.restore_thread.isRunning():
			try:
				self.restore_thread.stop()
				self.restore_thread.wait(2000)
			except:
				pass

		# Extra safety - in case 'worker' was overwritten
		if hasattr(self, 'worker') and hasattr(self.worker, 'isRunning') and self.worker.isRunning():
			try:
				self.worker.terminate()
				self.worker.wait(1000)
			except:
				pass

		event.accept()

	def on_move_finished(self, message):
		self.stop_btn.hide()
		self.stop_btn.setEnabled(True)
		self.preview_checkbox.setEnabled(True)
		self.progress_summary_label.setText("")
		
		# Re-enable all control buttons
		self.start_btn.setEnabled(True)
		self.select_source_btn.setEnabled(True)
		self.select_destination_btn.setEnabled(True)
		
		QMessageBox.information(self, "Process Complete", message)
		
		if self.transfer_canceled:
			logging.info("Transfer was canceled. Skipping symlink creation.")
			self.transfer_canceled = False
			return

		if self.preview_checkbox.isChecked():
			logging.info("Preview mode enabled — skipping symlink creation.")
			return

		source_drive, source_rel = os.path.splitdrive(self.source_path)
		source_basename = os.path.basename(self.source_path)
		if self.preserve_structure_cb.isChecked():
			source_relative_path = source_rel.lstrip(os.sep)
			destination_final_path = os.path.join(self.destination_path, source_relative_path)
		else:
			destination_final_path = os.path.join(self.destination_path, source_basename)

		logging.info(f"Attempting to create symlink: {self.source_path} -> {destination_final_path}")

		if os.path.exists(self.source_path):
			logging.info(f"Source directory still exists, attempting to remove: {self.source_path}")
			
			try:
				shutil.rmtree(self.source_path)
				logging.info(f"Successfully removed source directory: {self.source_path}")
			except Exception as e:
				logging.error(f"Failed to remove source directory: {e}")
				QMessageBox.critical(
					self, "Error Removing Source Directory",
					f"Could not remove the source directory:\n{self.source_path}\n\n"
					"Please check if it's open in another program and try again."
				)
				return

		if IS_WINDOWS:
			symlink_command = f'mklink /D "{self.source_path}" "{destination_final_path}"'
		else:
			symlink_command = f'ln -s "{destination_final_path}" "{self.source_path}"'

		try:
			result = subprocess.run(symlink_command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

			if result.returncode == 0:
				logging.info(f"Symlink successfully created: {self.source_path} -> {destination_final_path}")
				if os.path.islink(self.source_path):
					logging.info("Symlink verified.")
				else:
					logging.warning("Symlink creation reported success but was not verified.")

				record_symlink(self.source_path, destination_final_path, "symlink")
					
				QMessageBox.information(
					self, "Symlink Created",
					f"A symbolic link has been successfully created:\n\n"
					f"Source: {self.source_path}\n"
					f"Destination: {destination_final_path}\n\n"
					f"This mapping was added to:\n{get_default_map_path()}"
				)
			else:
				logging.error(f"Symlink creation failed: {result.stderr}")
				QMessageBox.critical(
					self, "Symlink Creation Failed",
					f"Error creating symlink:\n\n{result.stderr}\n\n"
					"Please check if you have the necessary permissions."
				)

		except Exception as e:
			logging.error(f"Exception creating symlink: {str(e)}")
			QMessageBox.critical(
				self, "Symlink Creation Error",
				f"An unexpected error occurred while creating the symlink:\n\n{str(e)}"
			)
	
	def create_symlink_only(self):
		if not self.source_path or not self.destination_path:
			QMessageBox.warning(self, "Missing Paths", "Please select both source and destination first.")
			return

		source_drive, source_rel = os.path.splitdrive(self.source_path)
		source_basename = os.path.basename(self.source_path)
		if self.preserve_structure_cb.isChecked():
			source_relative_path = source_rel.lstrip(os.sep)
			destination_final_path = os.path.join(self.destination_path, source_relative_path)
		else:
			destination_final_path = os.path.join(self.destination_path, source_basename)

		# Confirm the user has already moved their files and understands the source will be deleted
		reply = QMessageBox.warning(
			self,
			"Confirm Symlink Only",
			f"This will:\n\n"
			f"	1. DELETE the source folder:\n	   {self.source_path}\n\n"
			f"	2. Create a symlink pointing to:\n	   {destination_final_path}\n\n"
			f"Your files must already be at the destination before continuing.\n"
			f"If your files are NOT there yet, click No and use 'Start Move' instead.\n\n"
			f"Have you already moved your files to the destination?",
			QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
			QMessageBox.StandardButton.No
		)
		if reply != QMessageBox.StandardButton.Yes:
			logging.info("User cancelled symlink-only operation at confirmation prompt.")
			return

		# Verify the destination exists and has content before touching the source
		if not os.path.isdir(destination_final_path) or not os.listdir(destination_final_path):
			QMessageBox.critical(
				self,
				"Destination Not Found or Empty",
				f"The destination folder does not exist or is empty:\n\n{destination_final_path}\n\n"
				f"Please move your files there first, then try again.\n"
				f"Your source folder has NOT been modified."
			)
			logging.warning(f"Symlink-only aborted — destination missing or empty: {destination_final_path}")
			return

		if os.path.exists(self.source_path):
			try:
				shutil.rmtree(self.source_path)
				logging.info(f"Removed original source: {self.source_path} before symlink-only operation.")
			except Exception as e:
				logging.error(f"Failed to remove source for symlink-only: {e}")
				QMessageBox.critical(self, "Error", f"Could not remove original source folder:\n{e}")
				return

		try:
			if IS_WINDOWS:
				cmd = f'mklink /D "{self.source_path}" "{destination_final_path}"'
			else:
				cmd = f'ln -s "{destination_final_path}" "{self.source_path}"'

			result = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

			if result.returncode == 0:
				logging.info(f"Symlink (only) created: {self.source_path} → {destination_final_path}")
				record_symlink(self.source_path, destination_final_path, "symlink")
				QMessageBox.information(
					self,
					"Symlink Created",
					f"Symlink created:\n\n{self.source_path} → {destination_final_path}\n\n"
					f"This mapping was added to:\n{get_default_map_path()}"
				)
			else:
				raise RuntimeError(result.stderr)

		except Exception as e:
			logging.error(f"Symlink-only creation failed: {e}")
			QMessageBox.critical(self, "Symlink Error", f"Could not create symlink:\n{e}")


	def cancel_transfer(self):
		if hasattr(self, 'worker') and self.worker.isRunning():
			self.transfer_canceled = True
			self.worker._stop_requested = True
			self.stop_btn.setEnabled(False)
			self.stop_btn.setText("Cancelling...")

			if hasattr(self.worker, 'robocopy_process') and self.worker.robocopy_process:
				try:
					self.worker.robocopy_process.terminate()
					logging.info("Robocopy process terminated by user.")
				except Exception as e:
					logging.warning(f"Failed to terminate Robocopy: {e}")

	def start_symlink_check(self):
		selected_item = self.drive_selection.currentText()

		if selected_item == "Scan Specific Folder..." or not selected_item:
			selected_path = QFileDialog.getExistingDirectory(
				self, 
				"Select Folder to Scan for Symlinks",
				"", 
				QFileDialog.Option.ShowDirsOnly
			)
			if not selected_path:
				self.symlink_results.setText("Scan cancelled.")
				return
		else:
			selected_path = selected_item

		self.symlink_results.setText("Scanning for symlinks...\nThis may take a while on large drives...")
		self.symlink_instruction.setText(
			self.base_symlink_instruction +
			f"<br><br><span style='color: #61afef;'>Scanning <b>{selected_path}</b>...</span>"
		)

		self.check_symlinks_btn.setEnabled(False)
		self.scan_progress.show()

		try:
			self.worker = SymlinkCheckerThread(selected_path)
			self.worker.progress.connect(self.symlink_results.setText)
			self.worker.finished.connect(self.on_symlink_check_finished)
			self.worker.start()
		except Exception as e:
			self.symlink_results.setText(f"Failed to start scan:\n{str(e)}")
			self.check_symlinks_btn.setEnabled(True)
			self.scan_progress.hide()

	def backup_symlink_map(self):
		try:
			self._backup_symlink_map_impl()
		except Exception as e:
			logging.exception("Backup symlink map failed")
			QMessageBox.critical(
				self,
				"Backup Error",
				f"Backup failed:\n\n{e}\n\n{traceback.format_exc()}"
			)

	def _backup_symlink_map_impl(self):
		scan_text = self.symlink_results.toPlainText().strip()
		scanned = parse_symlink_scan_text(scan_text)

		default_path = get_default_map_path()
		auto_data = empty_link_map()
		if os.path.exists(default_path):
			try:
				auto_data = load_link_map(default_path)
			except Exception as e:
				QMessageBox.warning(self, "Map Read Error", f"Could not read auto-recorded map:\n{e}")

		if not scanned and not auto_data.get("links"):
			QMessageBox.information(
				self,
				"Nothing to Back Up",
				"No scanned symlinks and no auto-recorded map yet.\n\n"
				"Scan a drive/folder first, or create a symlink with this app."
			)
			return

		# Prefer current scan if it found anything; otherwise the running journal
		if scanned:
			data = empty_link_map()
			for item in scanned:
				upsert_link_entry(data, item["link"], item["target"], item.get("type", "symlink"))
			source_note = f"{len(scanned)} link(s) from the current scan"
		else:
			data = auto_data
			source_note = f"{len(data.get('links', []))} link(s) from the auto-recorded map"

		suggested = os.path.join(
			get_app_dir(),
			f"GameVault-symlink-map-{datetime.now().strftime('%Y-%m-%d')}.json"
		)
		save_path, _ = QFileDialog.getSaveFileName(
			self,
			"Save Symlink Map",
			suggested,
			"JSON Map (*.json)"
		)
		if not save_path:
			return

		try:
			save_link_map(data, save_path)
			# Keep the default journal in sync when exporting a scan
			if scanned:
				journal = auto_data
				for item in scanned:
					upsert_link_entry(journal, item["link"], item["target"], item.get("type", "symlink"))
				save_link_map(journal, default_path)

			QMessageBox.information(
				self,
				"Backup Saved",
				f"Saved {source_note} to:\n\n{save_path}\n\n"
				"Keep this file for OS reinstalls or drive upgrades.\n"
				"Use Restore Symlinks to recreate the links later."
			)
		except Exception as e:
			logging.error(f"Backup failed: {e}")
			QMessageBox.critical(self, "Backup Failed", f"Could not save map:\n{e}")

	def restore_symlink_map(self):
		open_path, _ = QFileDialog.getOpenFileName(
			self,
			"Open Symlink Map",
			get_default_map_path() if os.path.exists(get_default_map_path()) else get_app_dir(),
			"JSON Map (*.json)"
		)
		if not open_path:
			return

		try:
			data = load_link_map(open_path)
		except Exception as e:
			QMessageBox.critical(self, "Invalid Map", f"Could not read that file:\n{e}")
			return

		entries = data.get("links") or []
		if not entries:
			QMessageBox.information(self, "Empty Map", "That file does not contain any symlink entries.")
			return

		# ---- Drive-letter remap dialog ----
		remap_dialog = QDialog(self)
		remap_dialog.setWindowTitle("Restore Options — Drive Letter Remap")
		remap_dialog.setMinimumWidth(480)
		remap_layout = QVBoxLayout(remap_dialog)

		info = QLabel(
			f"Found <b>{len(entries)}</b> mapping(s) in:<br>"
			f"<span style='color:#61afef;'>{open_path}</span><br><br>"
			"Real folders at the link path are never deleted.<br>"
			"If a drive letter changed after your upgrade, enable remap below."
		)
		info.setWordWrap(True)
		info.setTextFormat(Qt.TextFormat.RichText)
		remap_layout.addWidget(info)

		enable_remap_cb = QCheckBox("Remap drive letter (e.g. E: → F:)")
		enable_remap_cb.setChecked(False)
		remap_layout.addWidget(enable_remap_cb)

		drive_row = QHBoxLayout()
		drive_row.addWidget(QLabel("Old drive:"))
		old_drive_edit = QComboBox()
		old_drive_edit.setEditable(True)
		old_drive_edit.addItems([f"{c}:" for c in "CDEFGHIJKLMNOPQRSTUVWXYZ"])
		old_drive_edit.setCurrentText("E:")
		drive_row.addWidget(old_drive_edit)

		drive_row.addWidget(QLabel("→  New drive:"))
		new_drive_edit = QComboBox()
		new_drive_edit.setEditable(True)
		new_drive_edit.addItems([f"{c}:" for c in "CDEFGHIJKLMNOPQRSTUVWXYZ"])
		new_drive_edit.setCurrentText("F:")
		drive_row.addWidget(new_drive_edit)
		remap_layout.addLayout(drive_row)

		remap_links_cb = QCheckBox("Remap link paths (where the symlink lives)")
		remap_links_cb.setChecked(True)
		remap_targets_cb = QCheckBox("Remap target paths (where the real data lives)")
		remap_targets_cb.setChecked(True)
		remap_layout.addWidget(remap_links_cb)
		remap_layout.addWidget(remap_targets_cb)

		def toggle_remap_controls(state):
			enabled = (state == Qt.CheckState.Checked.value)
			old_drive_edit.setEnabled(enabled)
			new_drive_edit.setEnabled(enabled)
			remap_links_cb.setEnabled(enabled)
			remap_targets_cb.setEnabled(enabled)

		enable_remap_cb.stateChanged.connect(toggle_remap_controls)
		toggle_remap_controls(Qt.CheckState.Unchecked.value)

		hint = QLabel(
			"<span style='color:#888; font-size:10pt;'>"
			"Tip: If only the data drive letter changed, uncheck “Remap link paths” "
			"so LaunchBox/emulator paths on C: stay the same."
			"</span>"
		)
		hint.setWordWrap(True)
		hint.setTextFormat(Qt.TextFormat.RichText)
		remap_layout.addWidget(hint)

		btn_row = QHBoxLayout()
		cancel_btn = QPushButton("Cancel")
		cancel_btn.clicked.connect(remap_dialog.reject)
		ok_btn = QPushButton("Continue → Preview")
		ok_btn.setStyleSheet("QPushButton { background-color: #28a745; font-weight: bold; }")
		ok_btn.clicked.connect(remap_dialog.accept)
		btn_row.addStretch()
		btn_row.addWidget(cancel_btn)
		btn_row.addWidget(ok_btn)
		remap_layout.addLayout(btn_row)

		if remap_dialog.exec() != QDialog.DialogCode.Accepted:
			return

		old_drive = new_drive = None
		remap_links = True
		remap_targets = True
		if enable_remap_cb.isChecked():
			old_drive = normalize_drive_letter(old_drive_edit.currentText())
			new_drive = normalize_drive_letter(new_drive_edit.currentText())
			if not old_drive or not new_drive:
				QMessageBox.warning(
					self, "Invalid Drive Letter",
					"Enter valid drive letters like E or E:."
				)
				return
			if old_drive == new_drive:
				QMessageBox.warning(
					self, "Same Drive Letter",
					"Old and new drive letters are the same. Uncheck remap or pick different letters."
				)
				return
			remap_links = remap_links_cb.isChecked()
			remap_targets = remap_targets_cb.isChecked()
			if not remap_links and not remap_targets:
				QMessageBox.warning(
					self, "Nothing Selected",
					"Enable at least one of: Remap link paths / Remap target paths."
				)
				return

		# Preview with remapped paths
		preview_lines = []
		for entry in entries[:15]:
			raw_link = entry.get("link", "")
			raw_target = entry.get("target", "")
			if old_drive and new_drive:
				link = remap_path(raw_link, old_drive, new_drive) if remap_links else normalize_path(raw_link)
				target = remap_path(raw_target, old_drive, new_drive) if remap_targets else normalize_path(raw_target)
			else:
				link = normalize_path(raw_link)
				target = normalize_path(raw_target)
			preview_lines.append(f"{link}  →  {target}")
		more = "" if len(entries) <= 15 else f"\n... and {len(entries) - 15} more"

		remap_summary = "No drive remap."
		if old_drive and new_drive:
			parts = []
			if remap_links:
				parts.append("link paths")
			if remap_targets:
				parts.append("target paths")
			remap_summary = f"Remap {old_drive} → {new_drive} on {', '.join(parts)}."

		confirm = QMessageBox.question(
			self,
			"Confirm Restore",
			f"Recreate {len(entries)} symlink(s)?\n\n"
			f"{remap_summary}\n\n"
			+ "\n".join(preview_lines) + more,
			QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
			QMessageBox.StandardButton.No
		)
		if confirm != QMessageBox.StandardButton.Yes:
			return

		self.restore_map_btn.setEnabled(False)
		self.backup_map_btn.setEnabled(False)
		self.scan_progress.show()
		self.symlink_results.setText("Restoring symlinks...")

		self.restore_thread = RestoreLinksThread(
			entries, old_drive, new_drive,
			remap_links=remap_links, remap_targets=remap_targets
		)
		self.restore_thread.progress.connect(self.symlink_results.setText)
		self.restore_thread.finished.connect(self.on_restore_finished)
		self.restore_thread.start()

	def on_restore_finished(self, result):
		self.scan_progress.hide()
		self.restore_map_btn.setEnabled(True)
		self.backup_map_btn.setEnabled(True)
		self.symlink_results.setText(result)
		QMessageBox.information(self, "Restore Finished", result[:2000] + ("…" if len(result) > 2000 else ""))

	def on_symlink_check_finished(self, result):
		selected_item = self.drive_selection.currentText()
		display_path = selected_item if selected_item != "Scan by Folder" else self.worker.path
		self.symlink_instruction.setText(
			self.base_symlink_instruction +
			f"<br><br><span style='color: #28a745; font-weight: bold;'>✔ Scan complete for {display_path}</span>"
		)

		self.symlink_results.setText(result)
		self.scan_progress.hide()
		self.check_symlinks_btn.setEnabled(True)

	def show_help_popup(self):
		help_text = """
			<h2 style='color: #61afef;'>How to Use GameVault-Relocator</h2>
			<ol style='color: white; font-size: 11pt;'>
			<li><b>Select Source Directory:</b><br>Pick the folder (game library, emulator folder, etc.) you want to move.</li><br>
			
			<li><b>Select Destination:</b><br>
				• With <b>"Preserve original folder structure"</b> checked (default): Choose root drive.<br>
				• Unchecked: Select exact destination folder.</li><br>
			
			<li><b>Preview Only Mode:</b><br>
				Check <b>"Preview Only (Dry Run)"</b> to see exactly how many files and how much space will be moved — without actually moving anything.<br>
				The Start button will turn orange and say <b>"🔍 Preview Move Only"</b>.</li><br>
			
			<li><b>Start Move + Create Symlink:</b><br>
				Moves your files using Robocopy (recommended on Windows) or native move, then automatically creates a symlink back to the original location.</li><br>
			
			<li><b>Create Symlink Only:</b><br>
				Use this if you have already moved the files manually. It will delete the source folder and create the symlink.<br>
				<span style='color:#ff9800;'>Disabled in Preview mode.</span></li><br>
			
			<li><b>Live Progress:</b><br>
				During transfer you will see real-time updates:<br>
				<b>Remaining: 12,458 files | 145.67 GB</b></li><br>
			
			<li><b>Check for Symlinks:</b><br>
				Scan any drive or folder for existing symbolic links and junctions.</li><br>
			
			<li><b>Backup Symlink Map:</b><br>
				Saves scanned links (or the auto-recorded map) to a JSON file.
				Every successful move/symlink is also appended to <b>GameVault-symlink-map.json</b> next to the app.</li><br>
			
			<li><b>Restore Symlinks:</b><br>
				Recreates links from a saved map after an OS reinstall or drive upgrade.<br>
				Optional <b>drive-letter remap</b> (e.g. E: → F:) with separate controls for
				link paths vs target paths — useful when only the data drive letter changed.
				Real folders are never deleted.</li><br>
			
			<li><b>View Logs:</b><br>
				Click <b>"View Log"</b> to see detailed operation history and troubleshooting info.</li><br>
			</ol>
			
			<hr style='border: 1px solid #61afef; margin: 12px 0;'>
						
			<p style='color:#98c379;'><b>Tip:</b> Always run GameVault-Relocator as Administrator on Windows to ensure symlink creation works properly.</p>
		"""
		dialog = QDialog(self)
		dialog.setWindowTitle("Help & What's New")
		dialog.resize(780, 620)

		layout = QVBoxLayout()

		text_edit = QTextEdit()
		text_edit.setReadOnly(True)
		text_edit.setHtml(help_text)
		text_edit.setTextInteractionFlags(
			Qt.TextInteractionFlag.TextSelectableByMouse |
			Qt.TextInteractionFlag.TextSelectableByKeyboard
		)
		layout.addWidget(text_edit)

		ok_button = QPushButton("Close")
		ok_button.clicked.connect(dialog.accept)
		layout.addWidget(ok_button, alignment=Qt.AlignmentFlag.AlignCenter)

		dialog.setLayout(layout)
		dialog.exec()

	def show_info_popup(self):
		dialog = QDialog(self)
		dialog.setWindowTitle(f"About GameVault-Relocator v{APP_VERSION}")
		dialog.setFixedSize(850, 550)

		def get_resource_path(filename):
			if hasattr(sys, '_MEIPASS'):
				return os.path.join(sys._MEIPASS, filename)
			return os.path.join(os.path.abspath("."), filename)

		background_path = get_resource_path("background.jpg")

		layout = QVBoxLayout(dialog)
		layout.setContentsMargins(0, 0, 0, 0)
		layout.setSpacing(0)

		# Background image
		bg_label = QLabel(dialog)
		pixmap = QPixmap(background_path).scaled(
			dialog.size(), 
			Qt.AspectRatioMode.KeepAspectRatioByExpanding, 
			Qt.TransformationMode.SmoothTransformation
		)
		bg_label.setPixmap(pixmap)
		bg_label.setGeometry(0, 0, dialog.width(), dialog.height())
		bg_label.lower()

		# Overlay with content
		overlay = QWidget(dialog)
		overlay.setGeometry(0, 0, dialog.width(), dialog.height())
		overlay.setStyleSheet("background-color: rgba(0, 0, 0, 180);")

		overlay_layout = QVBoxLayout(overlay)
		overlay_layout.setContentsMargins(50, 40, 50, 30)
		overlay_layout.setSpacing(20)

		info_text = (
			f"<h2 style='color: #61afef;'>GameVault-Relocator v{APP_VERSION}</h2>"
			"<p><b style='color:#98c379;'>Created by:</b> ScriptedBits</p>"
			"<p style='color:white;'>GameVault-Relocator is a passion project designed to save time by automating the process "
			"of moving large game folders to another drive and creating a symbolic link back to the original location.</p>"
			'<p style="color:#ffffff;"><b>Project URL:</b><br>'
			'<a href="https://github.com/ScriptedBits/GameVault-Relocator" style="color:#00ffff;">'
			"https://github.com/ScriptedBits/GameVault-Relocator</a></p>"
		)

		info_label = QLabel(info_text)
		info_label.setOpenExternalLinks(True)
		info_label.setTextFormat(Qt.TextFormat.RichText)
		info_label.setWordWrap(True)
		info_label.setStyleSheet("font-size: 11pt;")
		overlay_layout.addWidget(info_label)

		overlay_layout.addStretch()	  # Push button to bottom

		# OK Button at the bottom of window
		ok_button = QPushButton("OK")
		ok_button.setFixedSize(120, 40)
		ok_button.setStyleSheet("""
			QPushButton {
				background-color: #00ffff;
				color: #000000;
				font-weight: bold;
				border-radius: 6px;
				padding: 8px;
				font-size: 11pt;
			}
			QPushButton:hover {
				background-color: #00b3b3;
			}
			QPushButton:pressed {
				background-color: #009999;
			}
		""")
		ok_button.clicked.connect(dialog.accept)

		overlay_layout.addWidget(ok_button, alignment=Qt.AlignmentFlag.AlignCenter)

		dialog.setLayout(layout)
		dialog.exec()

	def show_log_viewer(self):
		log_path = LOG_FILE
		if not os.path.exists(log_path):
			QMessageBox.warning(self, "Log Not Found", "The log file does not exist.")
			return

		dialog = QDialog(self)
		dialog.setWindowTitle("Log Viewer")
		dialog.resize(700, 500)

		layout = QVBoxLayout()
		text_edit = QTextEdit()
		text_edit.setReadOnly(True)

		with open(log_path, 'r', encoding='mbcs', errors='replace') as f:
			text_edit.setText(f.read())

		layout.addWidget(text_edit)

		button_layout = QHBoxLayout()

		clear_button = QPushButton("Clear Log")
		clear_button.setFixedSize(100, 30)
		clear_button.setStyleSheet("background-color: #dc3545; color: white; font-weight: bold;")

		close_button = QPushButton("Close")
		close_button.setFixedSize(100, 30)

		def clear_log():
			reply = QMessageBox.question(
				self,
				"Confirm Clear Log",
				"Are you sure you want to clear the log file?",
				QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
			)
			if reply == QMessageBox.StandardButton.Yes:
				try:
					open(log_path, 'w').close()
					text_edit.setText("")
					logging.info("Log file cleared by user.")
				except Exception as e:
					QMessageBox.critical(self, "Error", f"Could not clear log file:\n{e}")

		clear_button.clicked.connect(clear_log)
		close_button.clicked.connect(dialog.accept)

		button_layout.addStretch()
		button_layout.addWidget(clear_button)
		button_layout.addSpacing(10)
		button_layout.addWidget(close_button)
		button_layout.addStretch()

		layout.addLayout(button_layout)

		dialog.setLayout(layout)
		dialog.exec()

	def center_window(self):
		frame_geometry = self.frameGeometry()
		screen_center = QGuiApplication.primaryScreen().geometry().center()
		frame_geometry.moveCenter(screen_center)
		self.move(frame_geometry.topLeft())

	def get_dark_theme(self):
		return """
			QWidget { background-color: #282c34; color: #abb2bf; font-size: 12pt; }
			QLabel { color: #ffffff; font-weight: bold; }
			QPushButton { 
				background-color: #61afef; 
				color: black; 
				border-radius: 4px; 
				padding: 4px; 
				font-size: 10pt; 
				min-height: 24px; 
			}
			QPushButton:hover { background-color: #528bbf; }
			QProgressBar {
				border: 2px solid #3c4049;
				border-radius: 5px;
				text-align: center;
				font-weight: bold;
				background-color: #3c4049;
				color: white;
			}
			QProgressBar::chunk {
				background-color: #28a745;
				width: 20px;
			}
			QCheckBox, QComboBox, QTextEdit { 
				background-color: #3c4049; 
				color: #ffffff; 
				border: 1px solid #61afef; 
			}
		"""
def install_exception_hook():
	"""Show errors in a dialog so an elevated console does not just close so you can see any errors"""
	def _hook(exc_type, exc, tb):
		msg = "".join(traceback.format_exception(exc_type, exc, tb))
		logging.error(msg)
		try:
			crash_path = os.path.join(get_app_dir(), "GameVault-Relocator-crash.log")
			with open(crash_path, "a", encoding="utf-8") as f:
				f.write(f"\n{datetime.now().isoformat()}\n{msg}\n")
		except Exception:
			crash_path = None
		try:
			extra = f"\n\nAlso written to:\n{crash_path}" if crash_path else ""
			QMessageBox.critical(None, "Unexpected Error", msg + extra)
		except Exception:
			print(msg, file=sys.stderr)

	sys.excepthook = _hook

if __name__ == "__main__":
	logging.info("GameVault-Relocator starting up...")
	install_exception_hook()
	app = QApplication(sys.argv)
	app.setStyle("Fusion")
	window = SymlinkMoverApp()
	window.show()
	logging.info("GameVault-Relocator GUI initialized and ready.")
	check_for_updates()
	sys.exit(app.exec())