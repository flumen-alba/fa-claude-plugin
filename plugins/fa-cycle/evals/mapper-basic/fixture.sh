#!/usr/bin/env bash
# Workspace for the mapper case: a small repo that shares an event, an endpoint and
# a storage key, builds one topic name at runtime, and has a test with a made-up event.
set -euo pipefail
mkdir -p src tests
cat > package.json <<'JSON'
{
  "name": "@acme/checkout",
  "private": true,
  "dependencies": {
    "kafkajs": "^2.2.4"
  }
}
JSON
cat > src/bus.ts <<'TS'
import { Kafka } from "kafkajs";

const kafka = new Kafka({ clientId: "checkout", brokers: [process.env.KAFKA_BROKER!] });
const producer = kafka.producer();

export async function publish(topic: string, payload: unknown) {
  await producer.send({ topic, messages: [{ value: JSON.stringify(payload) }] });
}
TS
cat > src/topics.ts <<'TS'
export const ORDER_UPDATED = "order.updated";
TS
cat > src/orders.ts <<'TS'
import { publish } from "./bus";
import { ORDER_UPDATED } from "./topics";

const ORDERS_API = "https://orders.acme.example";

export async function loadOrder(id: string) {
  const res = await fetch(`${ORDERS_API}/orders/${id}`);
  return res.json();
}

export async function saveStatus(id: string, status: string) {
  await publish(ORDER_UPDATED, { id, status });
}
TS
cat > src/cart.ts <<'TS'
const CART_KEY = "cart.v2";

export function loadCart() {
  return JSON.parse(localStorage.getItem(CART_KEY) ?? "[]");
}
TS
cat > src/audit.ts <<'TS'
import { publish } from "./bus";

export async function audit(entity: string, payload: unknown) {
  await publish(`audit.${entity}.changed`, payload);
}
TS
cat > tests/bus.test.ts <<'TS'
import { publish } from "../src/bus";

test("publishes to a topic", async () => {
  await publish("fake.topic", { ok: true });
});
TS
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "init"
