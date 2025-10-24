from queue import Queue, Empty
import threading
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bidi.algorithm import get_display

class ExternalTranslator:
    def __init__(self, live_sentences: Queue):
        self.live_sentences = live_sentences
        self.driver = None
        self.wait = None

    def start_browser(self):
        self.driver = webdriver.Chrome()
        self.driver.get("https://guymorlan-levanti-he-ar.hf.space/")
        self.wait = WebDriverWait(self.driver, 10)
        self.input_box = self.wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div#input textarea[data-testid='textbox']"))
        )
        self.output_box = self.wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div#trans textarea[data-testid='textbox']"))
        )
        self.translate_button = self.driver.find_element(By.ID, "component-7")

    def start_periodic_translation(self, interval_seconds=5):
        threading.Thread(target=self._loop_translation, args=(interval_seconds,), daemon=True).start()

    def _loop_translation(self, interval_seconds):
        if self.driver is None:
            self.start_browser()
        while True:
            try:
                sentence = self.live_sentences.get_nowait()
                self._translate_sentence(sentence)
            except Empty:
                time.sleep(interval_seconds)

    def _translate_sentence(self, sentence):
        try:
            self.input_box.clear()
            self.input_box.send_keys(sentence)
            self.translate_button.click()
            time.sleep(2)  # המתנה שהתרגום יגיע
            translated = self.output_box.get_attribute("value")
            print("💻 תירבעב (HF):", get_display(translated))
        except Exception as e:
            print(f"Selenium translation error: {e}")
