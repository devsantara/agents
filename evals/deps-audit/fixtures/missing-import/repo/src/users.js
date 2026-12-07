const crypto = require("node:crypto");

const users = new Map();

async function createUser({ email, password, displayName }) {
  const id = crypto.randomUUID();
  const salt = crypto.randomBytes(16).toString("hex");
  const hash = crypto.scryptSync(password, salt, 64).toString("hex");
  const user = { id, email, displayName, salt, hash };
  users.set(id, user);
  return user;
}

module.exports = { createUser };
