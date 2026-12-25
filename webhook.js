const BOT_TOKEN = "9209945509:AAGow33zZcga1lXlt3o9aywVfZnDKnWeJYQ";
const ADMIN_ID = "8342900782"; // Buyurtma keladigan Telegram ID

const PRODUCTS = [
  { id: "p1", name: "Krossovka Pro", price: "450 000 so'm" },
  { id: "p2", name: "Smart Soat X2", price: "320 000 so'm" },
  { id: "p3", name: "Quloqchin Air", price: "190 000 so'm" }
];

async function tg(method, body) {
  const res = await fetch(`https://api.telegram.org/bot${BOT_TOKEN}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  return res.json();
}

export default async function handler(req, res) {
  if (req.method !== "POST") {
    return res.status(200).send("Bot webhook ishlayapti.");
  }

  const update = req.body || {};

  try {
    // 1. Mahsulot tugmasi bosilganda
    if (update.callback_query) {
      const cq = update.callback_query;
      const chatId = cq.message.chat.id;
      const product = PRODUCTS.find((p) => p.id === cq.data);

      await tg("answerCallbackQuery", { callback_query_id: cq.id });

      if (product) {
        await tg("sendMessage", {
          chat_id: chatId,
          text:
            `Tanlandi: *${product.name}* (${product.price})\n\n` +
            `Shu xabarga *Reply* qilib, bitta xabarda yozing:\n` +
            `Ism, Telefon, Manzil`,
          parse_mode: "Markdown",
          reply_markup: { force_reply: true, selective: true }
        });
      }
      return res.status(200).json({ ok: true });
    }

    // 2. Xabarlar
    const msg = update.message;
    if (!msg) return res.status(200).json({ ok: true });

    const chatId = msg.chat.id;
    const text = (msg.text || "").trim();

    if (text === "/start") {
      await tg("sendMessage", {
        chat_id: chatId,
        text: "Do'konimizga xush kelibsiz! Mahsulot tanlang:",
        reply_markup: {
          inline_keyboard: PRODUCTS.map((p) => [
            { text: `${p.name} — ${p.price}`, callback_data: p.id }
          ])
        }
      });
      return res.status(200).json({ ok: true });
    }

    // Reply orqali buyurtma yuborilsa
    const replyText = msg.reply_to_message?.text || "";
    if (replyText.includes("Tanlandi:") && text) {
      const user = msg.from || {};
      const username = user.username ? `@${user.username}` : "yo'q";
      const orderMsg =
        `🛒 *Yangi buyurtma!*\n` +
        `${replyText.split("\n")[0]}\n` +
        `Mijoz: ${user.first_name || ""} (${username}, ID: \`${user.id}\`)\n` +
        `Ma'lumot: ${text}`;

      if (ADMIN_ID && ADMIN_ID !== "123456789") {
        await tg("sendMessage", {
          chat_id: ADMIN_ID,
          text: orderMsg,
          parse_mode: "Markdown"
        });
      }

      await tg("sendMessage", {
        chat_id: chatId,
        text: "✅ Buyurtmangiz qabul qilindi! Tez orada bog'lanamiz."
      });
      return res.status(200).json({ ok: true });
    }

    await tg("sendMessage", {
      chat_id: chatId,
      text: "Mahsulotlarni ko'rish uchun /start yuboring."
    });
  } catch (err) {
    console.error(err);
  }

  return res.status(200).json({ ok: true });
}