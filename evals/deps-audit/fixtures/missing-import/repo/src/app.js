const express = require("express");
const helmet = require("helmet");
const { createUser } = require("./users");

const app = express();
app.use(helmet());
app.use(express.json());

app.post("/signup", async (req, res) => {
  const { email, password, displayName } = req.body;
  const user = await createUser({ email, password, displayName });
  res.status(201).json({ id: user.id, email: user.email });
});

app.get("/healthz", (_req, res) => res.json({ ok: true }));

if (require.main === module) {
  app.listen(process.env.PORT || 3000);
}

module.exports = app;
