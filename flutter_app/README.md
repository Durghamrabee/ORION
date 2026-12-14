# Flutter desktop application

| File | Responsibility |
| --- | --- |
| lib/main.dart | Responsive command center, orb, metrics and approval controls |
| lib/core_client.dart | Bounded Python subprocess JSON transport |
| test/widget_test.dart | Widget, approval and narrow-layout regression |
| test/core_integration_test.dart | Real local Python IPC and idempotency |
| pubspec.yaml | Dart/Flutter package and SDK constraints |

The Windows runner is generated using the pinned Flutter SDK; it is not manually
duplicated in the repository. From the repository root use Start-ORION-Flutter.cmd.
See [Flutter guide](../docs/01-getting-started/FLUTTER.md).
