const http = require("node:http");
const ms = require("ms");
const { renderInvoice } = require("./render");

const REQUEST_TIMEOUT = ms("15s");

const server = http.createServer((req, res) => {
  if (req.method !== "POST" || req.url !== "/render") {
    res.writeHead(404).end();
    return;
  }
  let body = "";
  req.on("data", (chunk) => (body += chunk));
  req.on("end", () => {
    const { template, invoice } = JSON.parse(body);
    res.writeHead(200, { "content-type": "text/html" });
    res.end(renderInvoice(template, invoice));
  });
});

server.setTimeout(REQUEST_TIMEOUT);
server.listen(process.env.PORT || 3000);
