# ESP32 telemetry prototype

Classic ESP32 development board (not S2/S3/C3). The sketch reads ADC1 GPIO34 and
emits JSON at 115200 baud. No output pins, networking, flash action from ORION,
or calibration claims. Compile in Arduino IDE with the correct board package.
Use only voltages within the board's ADC input limits and common ground; do not
connect mains or industrial signals directly. Copy one serial JSON line into
the Lab telemetry parser. The parser validates data, not the device identity.
Physical upload and measurement remain manual and untested.
