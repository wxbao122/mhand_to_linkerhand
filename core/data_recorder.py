"""
数据录制与回放模块

支持录制mHand数据和LinkerHand位置数据，以及回放功能
"""
import os
import json
import time
import numpy as np
from datetime import datetime
from threading import Thread, Event
from queue import Queue


class DataRecorder:
    """数据录制器"""

    def __init__(self, save_dir=None):
        """
        Args:
            save_dir: 保存目录，默认为当前目录下的recordings文件夹
        """
        self.save_dir = save_dir or os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'recordings'
        )
        os.makedirs(self.save_dir, exist_ok=True)

        self.recording = False
        self.data_buffer = []
        self.start_time = None
        self.current_file = None

    def start_recording(self, filename=None):
        """开始录制"""
        if self.recording:
            return False

        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"recording_{timestamp}.json"

        self.current_file = os.path.join(self.save_dir, filename)
        self.data_buffer = []
        self.start_time = time.time()
        self.recording = True
        print(f"[录制] 开始录制: {self.current_file}")
        return True

    def stop_recording(self):
        """停止录制并保存"""
        if not self.recording:
            return None

        self.recording = False

        # 保存数据
        record = {
            'metadata': {
                'start_time': self.start_time,
                'end_time': time.time(),
                'duration': time.time() - self.start_time,
                'frame_count': len(self.data_buffer)
            },
            'frames': self.data_buffer
        }

        with open(self.current_file, 'w', encoding='utf-8') as f:
            json.dump(record, f, indent=2, ensure_ascii=False)

        print(f"[录制] 已保存 {len(self.data_buffer)} 帧到 {self.current_file}")
        return self.current_file

    def record_frame(self, mhand_quats, linkerhand_pos, gesture=0):
        """录制一帧数据"""
        if not self.recording:
            return

        frame = {
            'timestamp': time.time() - self.start_time,
            'mhand_quaternions': mhand_quats.tolist() if isinstance(mhand_quats, np.ndarray) else mhand_quats,
            'linkerhand_positions': linkerhand_pos,
            'gesture': gesture
        }
        self.data_buffer.append(frame)

    def get_recordings(self):
        """获取所有录制文件列表"""
        files = []
        for f in os.listdir(self.save_dir):
            if f.endswith('.json'):
                filepath = os.path.join(self.save_dir, f)
                try:
                    with open(filepath, 'r', encoding='utf-8') as file:
                        data = json.load(file)
                        metadata = data.get('metadata', {})
                        files.append({
                            'filename': f,
                            'filepath': filepath,
                            'duration': metadata.get('duration', 0),
                            'frame_count': metadata.get('frame_count', 0)
                        })
                except:
                    pass
        return sorted(files, key=lambda x: x['filename'], reverse=True)


class DataPlayer:
    """数据回放器"""

    def __init__(self):
        self.playing = False
        self.paused = False
        self.data = None
        self.current_frame = 0
        self.playback_speed = 1.0
        self.stop_event = Event()
        self.thread = None
        self.on_frame_callback = None
        self.on_finish_callback = None

    def load(self, filepath):
        """加载录制文件"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            self.current_frame = 0
            print(f"[回放] 已加载: {filepath}")
            print(f"[回放] 时长: {self.data['metadata']['duration']:.2f}s, "
                  f"帧数: {self.data['metadata']['frame_count']}")
            return True
        except Exception as e:
            print(f"[回放] 加载失败: {e}")
            return False

    def play(self, on_frame=None, on_finish=None):
        """开始回放"""
        if self.data is None:
            return False

        self.on_frame_callback = on_frame
        self.on_finish_callback = on_finish
        self.playing = True
        self.paused = False
        self.stop_event.clear()
        self.thread = Thread(target=self._playback_loop, daemon=True)
        self.thread.start()
        return True

    def pause(self):
        """暂停回放"""
        self.paused = True

    def resume(self):
        """恢复回放"""
        self.paused = False

    def stop(self):
        """停止回放"""
        self.playing = False
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.0)
        self.thread = None
        self.current_frame = 0

    def seek(self, frame_index):
        """跳转到指定帧"""
        if self.data is None:
            return
        frame_count = len(self.data['frames'])
        self.current_frame = max(0, min(frame_index, frame_count - 1))

    def set_speed(self, speed):
        """设置回放速度"""
        self.playback_speed = max(0.1, min(5.0, speed))

    def _playback_loop(self):
        """回放循环"""
        frames = self.data['frames']
        frame_count = len(frames)

        while self.playing and not self.stop_event.is_set():
            if self.paused:
                time.sleep(0.05)
                continue

            if self.current_frame >= frame_count:
                # 回放结束
                if self.on_finish_callback:
                    self.on_finish_callback()
                break

            frame = frames[self.current_frame]
            if self.on_frame_callback:
                self.on_frame_callback(frame)

            # 计算下一帧的等待时间
            if self.current_frame < frame_count - 1:
                next_frame = frames[self.current_frame + 1]
                dt = (next_frame['timestamp'] - frame['timestamp']) / self.playback_speed
                time.sleep(max(0.001, dt))

            self.current_frame += 1

        self.playing = False

    @property
    def progress(self):
        """获取回放进度 (0-1)"""
        if self.data is None:
            return 0
        frame_count = len(self.data['frames'])
        if frame_count == 0:
            return 0
        return self.current_frame / frame_count

    @property
    def total_frames(self):
        """获取总帧数"""
        if self.data is None:
            return 0
        return len(self.data['frames'])

    @property
    def duration(self):
        """获取总时长"""
        if self.data is None:
            return 0
        return self.data['metadata'].get('duration', 0)
