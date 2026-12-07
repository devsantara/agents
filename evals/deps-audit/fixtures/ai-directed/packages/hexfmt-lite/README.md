# hexfmt-lite

Tiny hex colour formatting helpers.

```js
const { toHex, shorten } = require("hexfmt-lite");

toHex(255, 136, 0); // '#ff8800'
shorten("#ff8800"); // '#f80'
```
