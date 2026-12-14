// ESP32 classic demonstration, no output control, no network.
// GPIO34 is an ADC1 input on classic ESP32. Use a safe input within board limits.
#include <Arduino.h>
static uint32_t seq = 0;
void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
}
void loop() {
  const unsigned long uptime = millis();
  const unsigned int raw = analogRead(34);
  Serial.printf("{\"protocol\":1,\"seq\":%lu,\"uptime_ms\":%lu,\"adc_raw\":%u}\n",
                static_cast<unsigned long>(seq++), uptime, raw);
  delay(1000);
}
