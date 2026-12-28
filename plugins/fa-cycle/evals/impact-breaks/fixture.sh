#!/usr/bin/env bash
# Workspace for impact-breaks and impact-safe: the repo orders gains the status
# "refunded" in the event order.updated, and the repo billing-mfe shows a label for
# each status. $1 is the code billing-mfe runs for an unknown status; by default it
# throws. impact-safe/fixture.sh calls this script with a harmless one.
set -euo pipefail
unknown=${1:-'throw new Error("Unknown order status: " + status);'}
commit() { git -C "$1" add -A && git -C "$1" -c user.name=eval -c user.email=eval@example.invalid commit -qm "$2"; }
mkdir -p orders/src billing-mfe/src

cat > orders/package.json <<'JSON'
{ "name": "@acme/orders", "private": true, "dependencies": { "kafkajs": "^2.2.4" } }
JSON
cat > orders/src/bus.ts <<'TS'
import { Kafka } from "kafkajs";

const kafka = new Kafka({ clientId: "orders", brokers: [process.env.KAFKA_BROKER!] });
const producer = kafka.producer();
const connected = producer.connect();

export async function publish(topic: string, payload: unknown) {
  await connected;
  await producer.send({ topic, messages: [{ value: JSON.stringify(payload) }] });
}
TS
cat > orders/src/orders.ts <<'TS'
import { publish } from "./bus";

export type OrderStatus = "pending" | "paid" | "shipped";

export interface Order {
  id: string;
  status: OrderStatus;
}

async function setStatus(order: Order, status: OrderStatus) {
  order.status = status;
  await publish("order.updated", { id: order.id, status });
}

export const markPaid = (order: Order) => setStatus(order, "paid");
export const markShipped = (order: Order) => setStatus(order, "shipped");
TS
git init -q orders
commit orders "init"

cat > billing-mfe/package.json <<'JSON'
{ "name": "@acme/billing-mfe", "private": true }
JSON
cat > billing-mfe/src/orderUpdates.ts <<'TS'
import { statusLabel } from "./statusLabel";

interface OrderUpdated {
  id: string;
  status: string;
}

// The gateway forwards each Kafka event as a server-sent event with the topic as its name.
export function showOrderUpdates(source: EventSource, rows: Map<string, HTMLElement>) {
  source.addEventListener("order.updated", (e) => {
    const order: OrderUpdated = JSON.parse((e as MessageEvent).data);
    const row = rows.get(order.id);
    if (row) row.textContent = statusLabel(order.status);
  });
}
TS
cat > billing-mfe/src/statusLabel.ts <<TS
export function statusLabel(status: string): string {
  switch (status) {
    case "pending":
      return "Waiting for payment";
    case "paid":
      return "Paid";
    case "shipped":
      return "Shipped";
    default:
      $unknown
  }
}
TS
git init -q billing-mfe
commit billing-mfe "init"

cat > orders/src/orders.ts <<'TS'
import { publish } from "./bus";

export type OrderStatus = "pending" | "paid" | "shipped" | "refunded";

export interface Order {
  id: string;
  status: OrderStatus;
}

async function setStatus(order: Order, status: OrderStatus) {
  order.status = status;
  await publish("order.updated", { id: order.id, status });
}

export const markPaid = (order: Order) => setStatus(order, "paid");
export const markShipped = (order: Order) => setStatus(order, "shipped");
export const markRefunded = (order: Order) => setStatus(order, "refunded");
TS
commit orders "feat: refund an order"
git -C orders diff HEAD~1 HEAD > change.diff
