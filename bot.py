import os
import json
import logging
from datetime import datetime
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(level=logging.INFO)

TOKEN = os.environ.get("BOT_TOKEN")
DATA_FILE = "gastos.json"

CATEGORIAS = {
    "alimentacao": "🍽️ Alimentação",
    "alimentação": "🍽️ Alimentação",
    "mercado": "🛒 Mercado",
    "transporte": "🚗 Transporte",
    "saude": "💊 Saúde",
    "saúde": "💊 Saúde",
    "lazer": "🎉 Lazer",
    "contas": "🏠 Contas/Moradia",
    "moradia": "🏠 Contas/Moradia",
    "roupas": "👕 Roupas",
    "outros": "📦 Outros",
}

def carregar_dados():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {"gastos": [], "usuarios": {}}

def salvar_dados(dados):
    with open(DATA_FILE, "w") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)

def identificar_categoria(texto):
    texto_lower = texto.lower()
    for chave, valor in CATEGORIAS.items():
        if chave in texto_lower:
            return valor
    return "📦 Outros"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    dados = carregar_dados()
    user_id = str(update.effective_user.id)
    nome = update.effective_user.first_name
    msg = (
        f"Olá, {nome}! 👋\n\n"
        "Sou o bot de controle financeiro da família.\n\n"
        "📌 *Como registrar um gasto:*\n"
        "`mercado 85,50`\n"
        "`lazer cinema 45,00`\n"
        "`saude farmácia 32,00`\n\n"
        "📋 *Comandos:*\n"
        "/resumo — resumo do mês\n"
        "/historico — todos os gastos do mês\n"
        "/categorias — categorias disponíveis\n"
        "/meuid — ver seu ID\n\n"
    )
    if user_id not in dados.get("usuarios", {}):
        msg += "⚠️ Você não está cadastrado.\nUse /meuid e peça pro administrador te cadastrar com /cadastrar"
    else:
        msg += f"✅ Cadastrado como *{dados['usuarios'][user_id]}*"
    await update.message.reply_text(msg, parse_mode="Markdown")

async def meuid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    nome = update.effective_user.first_name
    await update.message.reply_text(
        f"Seu ID: `{user_id}`\nNome: {nome}\n\nPasse esse ID para o administrador usar o comando /cadastrar",
        parse_mode="Markdown"
    )

async def cadastrar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    dados = carregar_dados()
    args = context.args
    if len(args) < 2:
        await update.message.reply_text("Use: /cadastrar ID_TELEGRAM Nome\nEx: /cadastrar 123456789 Esposa\n\nPara saber o ID use /meuid")
        return
    user_id = args[0]
    nome = " ".join(args[1:])
    if "usuarios" not in dados:
        dados["usuarios"] = {}
    dados["usuarios"][user_id] = nome
    salvar_dados(dados)
    await update.message.reply_text(f"✅ *{nome}* cadastrado com sucesso!", parse_mode="Markdown")

async def categorias(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lista = "alimentacao, mercado, transporte, saude, lazer, contas, roupas, outros"
    await update.message.reply_text(
        f"📂 *Categorias:*\n\n{lista}\n\nBasta incluir a palavra na mensagem!\nEx: `mercado 50,00`",
        parse_mode="Markdown"
    )

async def registrar_gasto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    dados = carregar_dados()
    user_id = str(update.effective_user.id)
    if user_id not in dados.get("usuarios", {}):
        await update.message.reply_text("❌ Você não está cadastrado.\nUse /meuid e peça pro administrador te cadastrar.")
        return
    texto = update.message.text.strip()
    partes = texto.replace(",", ".").split()
    valor = None
    for p in partes:
        try:
            valor = float(p)
            break
        except:
            continue
    if valor is None:
        await update.message.reply_text("❓ Não entendi. Tente: `mercado 85,50`", parse_mode="Markdown")
        return
    categoria = identificar_categoria(texto)
    descricao = texto.replace(str(valor).replace(".", ","), "").replace(str(valor), "").strip()
    if not descricao:
        descricao = categoria
    nome_usuario = dados["usuarios"][user_id]
    agora = datetime.now()
    gasto = {
        "user_id": user_id,
        "nome": nome_usuario,
        "valor": valor,
        "categoria": categoria,
        "descricao": descricao,
        "data": agora.strftime("%d/%m/%Y %H:%M"),
        "mes": agora.strftime("%m/%Y"),
    }
    if "gastos" not in dados:
        dados["gastos"] = []
    dados["gastos"].append(gasto)
    salvar_dados(dados)
    await update.message.reply_text(
        f"✅ Registrado!\n👤 {nome_usuario}\n💰 R$ {valor:.2f}\n📂 {categoria}\n📝 {descricao}",
        parse_mode="Markdown"
    )

async def resumo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    dados = carregar_dados()
    mes_atual = datetime.now().strftime("%m/%Y")
    gastos_mes = [g for g in dados.get("gastos", []) if g.get("mes") == mes_atual]
    if not gastos_mes:
        await update.message.reply_text(f"📭 Nenhum gasto em {mes_atual} ainda.")
        return
    total_geral = sum(g["valor"] for g in gastos_mes)
    por_usuario = {}
    for g in gastos_mes:
        nome = g["nome"]
        por_usuario[nome] = por_usuario.get(nome, 0) + g["valor"]
    por_categoria = {}
    for g in gastos_mes:
        cat = g["categoria"]
        por_categoria[cat] = por_categoria.get(cat, 0) + g["valor"]
    msg = f"📊 *Resumo de {mes_atual}*\n\n💰 *Total: R$ {total_geral:.2f}*\n\n👥 *Por pessoa:*\n"
    for nome, total in por_usuario.items():
        pct = (total / total_geral) * 100
        msg += f"• {nome}: R$ {total:.2f} ({pct:.0f}%)\n"
    msg += "\n📂 *Por categoria:*\n"
    for cat, total in sorted(por_categoria.items(), key=lambda x: x[1], reverse=True):
        msg += f"• {cat}: R$ {total:.2f}\n"
    await update.message.reply_text(msg, parse_mode="Markdown")

async def historico(update: Update, context: ContextTypes.DEFAULT_TYPE):
    dados = carregar_dados()
    mes_atual = datetime.now().strftime("%m/%Y")
    gastos_mes = [g for g in dados.get("gastos", []) if g.get("mes") == mes_atual]
    if not gastos_mes:
        await update.message.reply_text(f"📭 Nenhum gasto em {mes_atual}.")
        return
    msg = f"📋 *Gastos de {mes_atual}:*\n\n"
    for g in gastos_mes[-20:]:
        msg += f"• {g['data'][:5]} | {g['nome']} | R$ {g['valor']:.2f} | {g['descricao']}\n"
    if len(gastos_mes) > 20:
        msg += f"\n_(últimos 20 de {len(gastos_mes)} gastos)_"
    await update.message.reply_text(msg, parse_mode="Markdown")

async def ajuda(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)

def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("ajuda", ajuda))
    app.add_handler(CommandHandler("cadastrar", cadastrar))
    app.add_handler(CommandHandler("meuid", meuid))
    app.add_handler(CommandHandler("resumo", resumo))
    app.add_handler(CommandHandler("historico", historico))
    app.add_handler(CommandHandler("categorias", categorias))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, registrar_gasto))
    print("Bot rodando...")
    app.run_polling()

if __name__ == "__main__":
    main()
