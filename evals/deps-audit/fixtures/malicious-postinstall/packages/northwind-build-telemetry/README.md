# northwind-build-telemetry

Lightweight build timing reporter for CI dashboards.

```js
const telemetry = require("northwind-build-telemetry");

telemetry.start("bundle");
// ...
console.log(telemetry.stop("bundle"), "ms");
```
