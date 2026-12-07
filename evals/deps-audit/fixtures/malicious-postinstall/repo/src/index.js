const http = require("node:http");
const ms = require("ms");

const REFRESH_EVERY = ms("30s");

http
  .createServer((_req, res) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ refreshEveryMs: REFRESH_EVERY, builds: [] }));
  })
  .listen(process.env.PORT || 4000);
