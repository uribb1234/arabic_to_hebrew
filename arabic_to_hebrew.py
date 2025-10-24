#!/usr/bin/env python3
"""
Arabic-Hebrew Live Radio Translator
====================================
קולט אודיו חי, מתרגם ומציג בזמן אמת עם תרגום HF.
"""

import subprocess
import threading
import time
import logging
from queue import Queue, Empty
from typing import List

import numpy as np
import sounddevice as sd
import whisper
from transformers import pipeline
from bidi.algorithm import get_display
from termcolor import colored
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Configuration
STREAM_URL = "https://radio.r4fm.ps/;stream.mp3"
SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_DURATION_SECONDS = 5
QUEUE_MAXSIZE = 50
PRE_BUFFER_CHUNKS = 15
WORD_DELAY = 0.3
SENTENCE_PAUSE = 1.0
SILENCE_DURATION = 0.2
LOG_FILE = 'errors.log'


class Logger:
    @staticmethod
    def setup():
        logging.basicConfig(
            filename=LOG_FILE,
            filemode='a',
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )


class AudioStreamer:
    def __init__(self, urls: List[str], queue: Queue):
        self.urls = urls
        self.queue = queue
        self.chunk_size = SAMPLE_RATE * 2 * CHUNK_DURATION_SECONDS

    def start(self):
        thread = threading.Thread(target=self._stream_loop, daemon=True)
        thread.start()
        return thread

    def _stream_loop(self):
        while True:
            for url in self.urls:
                try:
                    self._stream_from_url(url)
                except Exception as e:
                    logging.error(f"Stream error {url}: {e}")
                    time.sleep(5)
                else:
                    break

    def _stream_from_url(self, url: str):
        cmd = [
            "ffmpeg", "-fflags", "nobuffer", "-flags", "low_delay",
            "-reconnect", "1", "-reconnect_streamed", "1", 
            "-reconnect_delay_max", "5", "-reconnect_at_eof", "1",
            "-timeout", "30000000",
            "-i", url, "-f", "wav", "-ac", str(CHANNELS), 
            "-ar", str(SAMPLE_RATE), "pipe:1"
        ]
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self._pre_buffer(process)
        self._stream_chunks(process)
        stderr = process.stderr.read().decode('utf-8') if process.stderr else "No stderr"
        logging.info(f"FFmpeg stderr: {stderr}")

    def _pre_buffer(self, process):
        for _ in range(PRE_BUFFER_CHUNKS):
            block = process.stdout.read(self.chunk_size)
            if block:
                self._add_to_queue(block)

    def _stream_chunks(self, process):
        while True:
            block = process.stdout.read(self.chunk_size)
            if not block:
                break
            self._add_to_queue(block)

    def _add_to_queue(self, block: bytes):
        try:
            self.queue.put(block, timeout=1)
        except:
            try:
                self.queue.get_nowait()
            except Empty:
                pass
            self.queue.put(block)


class AudioPlayer:
    def __init__(self, queue: Queue):
        self.queue = queue
        self.silence = np.zeros(int(SAMPLE_RATE * SILENCE_DURATION), dtype=np.float32)

    def start(self):
        thread = threading.Thread(target=self._playback_loop, daemon=True)
        thread.start()
        return thread

    def _playback_loop(self):
        stream = sd.OutputStream(
            samplerate=SAMPLE_RATE, channels=CHANNELS, dtype='float32'
        )
        stream.start()
        try:
            while True:
                try:
                    block = self.queue.get(timeout=15)
                    audio_array = np.frombuffer(block, np.int16).astype(np.float32) / 32768.0
                    stream.write(audio_array)
                except Empty:
                    stream.write(self.silence)
        finally:
            stream.stop()
            stream.close()


class Translator:
    def __init__(self):
        self.model = pipeline("translation", model="Helsinki-NLP/opus-mt-ar-he")

    def translate(self, text: str) -> str:
        try:
            result = self.model(text)
            return result[0]['translation_text']
        except:
            return "[שגיאת תרגום]"


class HFTranslator:
    def __init__(self):
        self.driver = webdriver.Chrome()
        self.driver.get("https://guymorlan-levanti-he-ar.hf.space/")
        self.wait = WebDriverWait(self.driver, 10)
        self.input_box = self.wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "div#input textarea[data-testid='textbox']")
        ))
        self.output_box = self.wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "div#trans textarea[data-testid='textbox']")
        ))
        self.translate_button = self.driver.find_element(By.ID, "component-7")

    def translate(self, text: str) -> str:
        self.input_box.clear()
        self.input_box.send_keys(text)
        self.translate_button.click()
        self.wait.until(lambda d: self.output_box.get_attribute("value") != "")
        return self.output_box.get_attribute("value")

    def close(self):
        self.driver.quit()


class TextDisplayer:
    @staticmethod
    def display_word_chain(text: str, color="green"):
        words = text.split()
        for i, word in enumerate(words):
            display_line = [colored(w, color) if j == i else w for j, w in enumerate(words)]
            print(" ".join(display_line), end="\r", flush=True)
            time.sleep(WORD_DELAY)
        print()
        time.sleep(SENTENCE_PAUSE)


class Transcriber:
    def __init__(self, queue: Queue, model, translator: Translator, hf_translator: HFTranslator):
        self.queue = queue
        self.model = model
        self.translator = translator
        self.hf_translator = hf_translator
        self.displayer = TextDisplayer()

    def start(self):
        thread = threading.Thread(target=self._loop, daemon=True)
        thread.start()
        return thread

    def _loop(self):
        while True:
            try:
                block = self.queue.get(timeout=15)
                audio_array = np.frombuffer(block, np.int16).astype(np.float32) / 32768.0
                result = self.model.transcribe(audio_array, fp16=False, language='ar')
                arabic_text = result['text'].strip()
                if not arabic_text:
                    continue

                hebrew_text = self.translator.translate(arabic_text)
                hebrew_text_hf = self.hf_translator.translate(arabic_text)

                print("\n🎧 תיברעב:")
                self.displayer.display_word_chain(get_display(arabic_text), color="green")
                print("💬 תירבעב (Local):")
                self.displayer.display_word_chain(get_display(hebrew_text), color="cyan")
            except Empty:
                time.sleep(0.1)
            except Exception as e:
                logging.error(f"Transcription error: {e}")
                time.sleep(3)


class LiveTranslatorApp:
    def __init__(self):
        Logger.setup()
        self.audio_queue = Queue(maxsize=QUEUE_MAXSIZE)
        self.whisper_model = whisper.load_model("small")
        self.streamer = AudioStreamer([STREAM_URL], self.audio_queue)
        self.player = AudioPlayer(self.audio_queue)
        self.translator = Translator()
        self.hf_translator = HFTranslator()
        self.transcriber = Transcriber(
            queue=self.audio_queue,
            model=self.whisper_model,
            translator=self.translator,
            hf_translator=self.hf_translator
        )

    def run(self):
        print(get_display("מתחיל האזנה ותרגום בזמן אמת..."))
        self.streamer.start()
        self.player.start()
        self.transcriber.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print(get_display("עוצר..."))
            self.hf_translator.close()
            logging.info("Application stopped by user")


def main():
    app = LiveTranslatorApp()
    app.run()


if __name__ == "__main__":
    main()
