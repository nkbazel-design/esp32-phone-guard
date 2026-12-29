/* Phone guard, ESP32-C3 SuperMini: the phone guard's arm (SG90 servo) and voice (MAX98357A).
   Wiring: servo signal GPIO3 | amplifier BCLK GPIO4, LRC GPIO5, DIN GPIO6 | servo and amplifier power from 5V, all GND together
   The laptop sends lines over USB:
     ?          status
     G angle    go to any angle -10 to 200, slowly (to find the limits)
     L lo hi    save the two limits on the board (they stay after power off)     V 1-20  speed, saved too
     U   sign up (to hi)     D   sign down (to lo).   U and D are the only moves of the guard, nothing goes past the limits
     A bytes    then sound: 16 kHz, 16 bit, mono, in pieces of up to 1024 bytes. The board answers k after each piece.  */
#include <ESP_I2S.h>
#define SERVO 3
#include <Preferences.h>
Preferences mem; I2SClass i2s; bool sound = false;
int lo = 60, hi = 120, speed = 4;         // degrees, degrees, degrees per 20 ms
#define NONE -99
#define LEAST -10
#define MOST 200                          // a little past 0-180, to find the real ends of this servo
volatile int goal = NONE;                 // NONE: no order yet, the servo gets no signal and stays still

void put(float a) { ledcWrite(SERVO, (uint32_t)((500 + a * 1900 / 180) / 20000 * 16384)); }
void arm(void *) {                      // one soft move to the goal, then the signal stops so the servo does not tremble
  float at = NONE; int rest = 0;
  for (;;) {
    int to = goal;
    if (to != NONE) {
      if (at == NONE) at = to;                // the first position is unknown
      if (fabs(to - at) > .1) { float d = to - at, v = min(speed * 1.0f, 0.4f + fabsf(d) * .15f); at += constrain(d, -v, v); put(at); rest = 0; }
      else if (rest < 40) { put(at); if (++rest == 40) ledcWrite(SERVO, 0); }
    }
    vTaskDelay(pdMS_TO_TICKS(20));
  }
}
void play(uint32_t left) {
  static uint8_t in[1024]; static int16_t out[1024];
  while (left) {
    size_t want = min<uint32_t>(left, sizeof in), got = Serial.readBytes(in, want); if (got != want) { Serial.println("SOUND CUT"); return; }
    int16_t *s = (int16_t *)in; for (size_t i = 0; i < got / 2; i++) out[2 * i] = out[2 * i + 1] = s[i];
    if (sound) i2s.write((uint8_t *)out, got * 2); left -= got; Serial.write('k');
  }
  memset(out, 0, sizeof out); if (sound) for (int i = 0; i < 4; i++) i2s.write((uint8_t *)out, sizeof out);   // end in silence
  Serial.println("\nDONE");
}
void setup() {
  Serial.setRxBufferSize(4096); Serial.begin(115200); Serial.setTimeout(1000);
  mem.begin("guard"); lo = mem.getInt("lo", lo); hi = mem.getInt("hi", hi); speed = mem.getInt("v", speed);
  ledcAttach(SERVO, 50, 14); ledcWrite(SERVO, 0); i2s.setPins(4, 5, 6); sound = i2s.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO);
  xTaskCreate(arm, "arm", 3072, nullptr, 2, nullptr); Serial.println("READY guard");
}
void loop() {
  if (!Serial.available()) { delay(2); return; }
  String l = Serial.readStringUntil('\n'); l.trim(); long v = l.substring(1).toInt();
  if (l[0] == '?') Serial.printf("GUARD goal=%d lo=%d hi=%d speed=%d sound=%d\n", goal, lo, hi, speed, sound);
  else if (l[0] == 'G') { goal = constrain(v, LEAST, MOST); Serial.println("OK"); }
  else if (l[0] == 'U') { goal = hi; Serial.println("OK"); }
  else if (l[0] == 'D') { goal = lo; Serial.println("OK"); }
  else if (l[0] == 'V') { speed = constrain(v, 1, 20); mem.putInt("v", speed); Serial.println("OK"); }
  else if (l[0] == 'L') { int a, b; if (sscanf(l.c_str() + 1, "%d %d", &a, &b) == 2 && a >= LEAST && a <= MOST && b >= LEAST && b <= MOST) { lo = a; hi = b; mem.putInt("lo", lo); mem.putInt("hi", hi); Serial.println("OK"); } else Serial.println("BAD"); }
  else if (l[0] == 'A') { if (v > 0 && v < 2000000) play(v); else Serial.println("BAD"); }
}
