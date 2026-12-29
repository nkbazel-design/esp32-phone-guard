/* Phone guard, ESP32-CAM: colour pictures for the laptop over USB (921600 baud).
   Board in Arduino IDE: esp32 > AI Thinker ESP32-CAM. No Wi-Fi.
   Laptop sends:  R = start stream, P = pause, I = details, Q + 1 byte = quality 10-95, W + 2 bytes = sensor register
   Board answers: A5 5A, type (F picture, A done, I or E text), length (4 bytes), data */
#include "esp_camera.h"
#include "img_converters.h"
#define W 320
#define H 240
char info[120] = "camera not started";
volatile uint32_t takeMs = 0, packMs = 0; volatile uint8_t quality = 45; volatile bool stream = false;
struct Jpg { uint8_t *data; size_t len; uint32_t n; };
QueueHandle_t done[2]; SemaphoreHandle_t camLock; uint32_t turn = 0;

void answer(char type, const uint8_t *d, uint32_t len) { uint8_t h[7] = {0xA5, 0x5A, (uint8_t)type}; memcpy(h + 3, &len, 4); Serial.write(h, 7); if (len) Serial.write(d, len); }

void fullView(sensor_t *s) {            // whole sensor, 1 of every 5 points = 320x240, colours stay whole
  const uint8_t r[][2] = {{0xfe,0}, {0x90,1}, {0x09,0},{0x0a,0},{0x0b,0},{0x0c,0}, {0x0d,1208 >> 8},{0x0e,1208 & 255},{0x0f,1616 >> 8},{0x10,1616 & 255},
    {0x99,0x55},{0x9b,0},{0x9c,0},{0x9d,0},{0x9e,0},{0x9f,0},{0xa0,0},{0xa1,0},{0xa2,0}};
  for (auto &x : r) s->set_reg(s, x[0], 0xff, x[1]);
}
bool startCamera() {
  camera_config_t c = {}; c.ledc_channel = LEDC_CHANNEL_0; c.ledc_timer = LEDC_TIMER_0;
  c.pin_d0 = 5; c.pin_d1 = 18; c.pin_d2 = 19; c.pin_d3 = 21; c.pin_d4 = 36; c.pin_d5 = 39; c.pin_d6 = 34; c.pin_d7 = 35;
  c.pin_xclk = 0; c.pin_pclk = 22; c.pin_vsync = 25; c.pin_href = 23; c.pin_sccb_sda = 26; c.pin_sccb_scl = 27; c.pin_pwdn = 32; c.pin_reset = -1;
  c.xclk_freq_hz = 20000000; c.pixel_format = PIXFORMAT_RGB565; c.frame_size = FRAMESIZE_QVGA; c.fb_count = 3; c.fb_location = CAMERA_FB_IN_PSRAM; c.grab_mode = CAMERA_GRAB_LATEST;
  esp_err_t e = esp_camera_init(&c);
  if (e != ESP_OK) { snprintf(info, sizeof info, "camera start failed, code 0x%x, psram %d", e, psramFound()); return false; }
  sensor_t *s = esp_camera_sensor_get(); if (s->id.PID == GC2145_PID) fullView(s);
  snprintf(info, sizeof info, "camera 0x%04x", s->id.PID); return true;
}
void packer(void *arg) {                // one on each core, they take pictures in turn
  int me = (int)arg;
  for (;;) {
    if (!stream) { vTaskDelay(5); continue; }
    xSemaphoreTake(camLock, portMAX_DELAY);
    if ((turn & 1) != me) { xSemaphoreGive(camLock); vTaskDelay(1); continue; }
    uint32_t t = millis(); camera_fb_t *fb = esp_camera_fb_get(); takeMs = millis() - t; uint32_t n = turn++;
    xSemaphoreGive(camLock);
    Jpg j = {nullptr, 0, n};
    if (fb) { t = millis(); if (!frame2jpg(fb, quality, &j.data, &j.len)) { free(j.data); j.data = nullptr; j.len = 0; } esp_camera_fb_return(fb); packMs = millis() - t; }
    xQueueSend(done[me], &j, portMAX_DELAY);
  }
}
void setup() {
  pinMode(4, OUTPUT); digitalWrite(4, LOW); Serial.setTxBufferSize(8192); Serial.begin(921600);
  bool ok = startCamera(); camLock = xSemaphoreCreateMutex();
  for (int i = 0; i < 2; i++) { done[i] = xQueueCreate(1, sizeof(Jpg)); if (ok) xTaskCreatePinnedToCore(packer, "pack", 8192, (void *)i, 1, nullptr, i); }
}
void loop() {
  static int next = 0; Jpg j;
  if (xQueueReceive(done[next], &j, 1)) { next ^= 1; if (j.len) answer('F', j.data, j.len); free(j.data); }
  if (!Serial.available()) return;
  int c = Serial.read(); uint8_t r[2];
  if (c == 'R') { stream = true; answer('A', nullptr, 0); }
  else if (c == 'P') { stream = false; answer('A', nullptr, 0); }
  else if (c == 'I') { char f[180]; snprintf(f, sizeof f, "%s, take %u ms, pack %u ms, heap %u", info, (unsigned)takeMs, (unsigned)packMs, (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL)); answer('I', (uint8_t *)f, strlen(f)); }
  else if (c == 'D') { camera_fb_t *fb = esp_camera_fb_get(); if (fb) { answer('D', fb->buf, fb->len); esp_camera_fb_return(fb); } }   // one raw picture, for tests while paused
  else if (c == 'Q') { if (Serial.readBytes(r, 1) == 1 && r[0] >= 10 && r[0] <= 95) quality = r[0]; answer('A', nullptr, 0); }
  else if (c == 'W') { if (Serial.readBytes(r, 2) == 2) { sensor_t *s = esp_camera_sensor_get(); if (s) s->set_reg(s, r[0], 0xff, r[1]); } answer('A', nullptr, 0); }
}
