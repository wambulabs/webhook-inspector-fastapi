const endpoint = location.origin + "/webhooks/demo";
const status = document.getElementById("status");
const list = document.getElementById("events");
const sample = document.getElementById("sample");

document.getElementById("endpoint").textContent = endpoint;

function notify(message) {
  status.textContent = message;
}

async function inspect(id) {
  try {
    const response = await fetch(`/api/events/${id}`);

    if (!response.ok) throw new Error("Unable to load delivery.");

    const event = await response.json();

    document.getElementById("metadata").textContent =
      `${event.channel} | ${event.byte_count} bytes | ` +
      new Date(event.received_at).toLocaleString();

    document.getElementById("headers").textContent =
      JSON.stringify(event.headers, null, 2);

    document.getElementById("payload").textContent =
      JSON.stringify(event.payload, null, 2);

  } catch (error) {
    notify(error.message);
  }
}

async function refresh() {
  try {
    const response = await fetch("/api/events");

    if (!response.ok) throw new Error("Unable to load history.");

    const events = await response.json();

    list.replaceChildren();

    if (!events.length) {
      list.textContent = "No webhook deliveries yet.";
      return;
    }

    for (const event of events) {
      const button = document.createElement("button");
      button.className = "event";
      button.textContent = `${event.channel} #${event.id}`;

      const time = document.createElement("small");
      time.textContent = new Date(event.received_at).toLocaleString();

      button.append(time);
      button.onclick = () => inspect(event.id);
      list.append(button);
    }

    await inspect(events[0].id);

  } catch (error) {
    notify(error.message);
  }
}

sample.onclick = async () => {
  sample.disabled = true;
  sample.textContent = "Sending...";

  try {
    const response = await fetch("/webhooks/demo", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Event-Type": "order.created",
      },
      body: JSON.stringify({
        event: "order.created",
        data: {
          order_id: "ORD-001",
          amount: 1000,
          currency: "KES",
          status: "created",
        },
      }),
    });

    if (!response.ok) throw new Error("Test delivery failed.");

    notify("Test webhook received successfully.");
    await refresh();

  } catch (error) {
    notify(error.message);
  } finally {
    sample.disabled = false;
    sample.textContent = "Send test webhook";
  }
};

document.getElementById("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(endpoint);
    notify("Webhook endpoint copied.");
  } catch {
    notify("Copy the displayed endpoint manually.");
  }
};

document.getElementById("refresh").onclick = refresh;

refresh();
