import discord
from discord.ext import commands
from discord import ui
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from discord.utils import utcnow
import re
import asyncio


import json, os, time
from datetime import datetime, timedelta

def guardar_json(nombre, datos):
    with open(nombre, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=4, ensure_ascii=False)

def cargar_json(nombre):
    if not os.path.exists(nombre):
        return {}
    try:
        with open(nombre, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return {}

async def enviar_log(bot, embed):
    canal = bot.get_channel(LOG_CHANNEL_ID)
    if canal:
        await canal.send(embed=embed)

user_warns = cargar_json("user_warns.json")
mutes = cargar_json("mutes.json")
tickets = cargar_json("tickets.json")

LOG_CHANNEL_ID = 1433213664646660179
user_messages = {}


TOKEN = os.getenv("TOKEN")
GUILD_ID = 1432454950360846348
CANAL_MM_ID = 1432465781081374761
CANAL_SEGURIDAD_ID = 1432454951396708544

ROLES_MM = {
    "50M": 1432467175607762978,
    "100M": 1432467164798914581,
    "150M": 1432467312996253846,   # ⬅️ PON AQUÍ EL ID REAL DEL ROL 150M
    "200M": 1432467351814803619,   # ⬅️ PON AQUÍ EL ID REAL DEL ROL 200M
    "Big Trade": 1455877891224113214
}

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)
SERVIDOR_PERMITIDO = 1432454950360846348

@bot.check
async def global_check(ctx):
    if ctx.guild and ctx.guild.id != SERVIDOR_PERMITIDO:
        await ctx.send("❌ Este bot solo funciona en el servidor autorizado.")
        return False
    return True

message_count = defaultdict(int)

class TicketButtons(ui.View):
    def __init__(self, usuario: discord.Member | None = None):
        super().__init__(timeout=None)
        self.usuario = usuario


    @ui.button(label="❌ Cerrar Ticket", style=discord.ButtonStyle.red, custom_id="cerrar_ticket")
    async def cerrar(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.guild_permissions.manage_channels or interaction.user == self.usuario:
            await interaction.response.send_message("🧹 Cerrando ticket...", ephemeral=True)
            await interaction.channel.delete()
        else:
            await interaction.response.send_message("❌ No tienes permiso para cerrar este ticket.", ephemeral=True)

    @ui.button(label="🗒️ Transcribir Ticket", style=discord.ButtonStyle.blurple, custom_id="transcribir_ticket")
    async def transcribir(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.guild_permissions.manage_channels or interaction.user == self.usuario:
            overwrites = interaction.channel.overwrites
            if self.usuario in overwrites:
                overwrites[self.usuario] = discord.PermissionOverwrite(read_messages=False, send_messages=False)
                await interaction.channel.edit(overwrites=overwrites)
                await interaction.response.send_message("🗒️ Ticket transcrito (el usuario ya no tiene acceso).", ephemeral=True)
            else:
                await interaction.response.send_message("⚠️ El usuario ya no tiene acceso.", ephemeral=True)
        else:
            await interaction.response.send_message("❌ No tienes permiso para transcribir este ticket.", ephemeral=True)

class MMSelect(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Solicitar MM de 50M", value="50M"),
            discord.SelectOption(label="Solicitar MM de 100M", value="100M"),
            discord.SelectOption(label="Solicitar MM de 150M", value="150M"),
            discord.SelectOption(label="Solicitar MM de 200M", value="200M"),
            discord.SelectOption(label="Solicitar MM Big Trade", value="Big Trade"),
        ]
        super().__init__(
            placeholder="Selecciona el MM que deseas solicitar",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="mm_select_menu"
        )

    async def callback(self, interaction: discord.Interaction):
        mm_valor = self.values[0]
        guild = interaction.guild
        rol_id = ROLES_MM[mm_valor]
        rol = guild.get_role(rol_id)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            rol: discord.PermissionOverwrite(read_messages=True, send_messages=True),
            interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_channels=True)
        }

        canal_nombre = f"mm-{interaction.user.name}-{mm_valor.lower().replace(' ', '-')}"
        for canal in guild.text_channels:
            if canal.name.startswith(f"mm-{interaction.user.name}"):
                return await interaction.response.send_message(
                    "⚠️ Ya tienes un ticket abierto.", ephemeral=True
                )

        try:
            canal = await guild.create_text_channel(canal_nombre, overwrites=overwrites)

            fecha = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
            embed = discord.Embed(
                title="🎟️ Nuevo Ticket de MM",
                description=(
                    f"👤 **Usuario:** {interaction.user.mention}\n"
                    f"💰 **MM solicitado:** `{mm_valor}`\n"
                    f"🕒 **Hora:** `{fecha}`\n\n"
                    f"📢 **Atención:** {rol.mention}, por favor atiendan este ticket."
                ),
                color=discord.Color.orange(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Sistema de MM - Spain Games Security")

            await canal.send(
                content=rol.mention,
                embed=embed,
                view=TicketButtons(interaction.user)
            )
            await interaction.response.send_message(
                f"✅ Ticket creado: {canal.mention}", ephemeral=True
            )

        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ No tengo permisos para crear el canal.", ephemeral=True
            )
        except discord.HTTPException as e:
            await interaction.response.send_message(
                f"⚠️ Error al crear canal: {e}", ephemeral=True
            )


class MMView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(MMSelect())

@bot.command()
async def help(ctx):
    embed = discord.Embed(
        title="🤖 Panel de Ayuda | Spain Community Games",
        description=(
            "Bienvenido al sistema de comandos del servidor.\n"
            "Usa los comandos con el prefijo **!**\n\n"
            "🔒 *Algunos comandos requieren permisos de moderación o administración.*"
        ),
        color=discord.Color.blurple(),
        timestamp=datetime.now()
    )

    # 🛡️ Moderación
    embed.add_field(
        name="🛡️ Moderación",
        value=(
            "`!warn @usuario <motivo>` → Advertir a un usuario\n"
            "`!warns @usuario` → Ver advertencias\n"
            "`!removewarn @usuario` → Quitar advertencia\n"
            "`!mute @usuario <min>` → Silenciar temporalmente\n"
            "`!unmute @usuario` → Quitar silencio\n"
            "`!kick @usuario <razón>` → Expulsar usuario\n"
            "`!ban @usuario <razón>` → Banear usuario\n"
            "`!clear <cantidad>` → Borrar mensajes"
        ),
        inline=False
    )

    # 🎟️ Tickets y MM
    embed.add_field(
        name="🎟️ Tickets y Middleman",
        value=(
            "`!closeticket` → Cierra un ticket/MM\n"
            "`!tickets` → Ver tickets abiertos\n\n"
            "💰 **Sistema MM:**\n"
            "Solicita un MM oficial desde:\n"
            "<#1432465781081374761>\n\n"
            "**Valores disponibles:**\n"
            f"• <@&{ROLES_MM['50M']}>\n"
            f"• <@&{ROLES_MM['100M']}>\n"
            f"• <@&{ROLES_MM['150M']}>\n"
            f"• <@&{ROLES_MM['200M']}>\n"
            f"• <@&{ROLES_MM['Big Trade']}>"
        ),
        inline=False
    )



    # 🔧 Administración
    embed.add_field(
        name="🔧 Administración",
        value=(
            "`!lock` → Bloquear canal\n"
            "`!unlock` → Desbloquear canal\n"
            "`!announce <mensaje>` → Anuncio en embed\n"
            "`!userinfo [usuario]` → Info de usuario\n"
            "`!serverinfo` → Info del servidor"
        ),
        inline=False
    )

    # ℹ️ Utilidad
    embed.add_field(
        name="ℹ️ Utilidad",
        value=(
            "`!ping` → Latencia del bot\n"
            "`!uptime` → Tiempo activo\n"
            "`!rules` → Reglas del trade con MM\n"
            "`!help` → Ver este menú"
        ),
        inline=False
    )

    embed.set_thumbnail(url=ctx.guild.icon.url if ctx.guild.icon else None)
    embed.set_footer(
        text=f"Solicitado por {ctx.author.display_name} • Bot desarrollado por <@1355214272548049087>",
        icon_url=ctx.author.avatar.url if ctx.author.avatar else None
    )

    await ctx.send(embed=embed)


@bot.command()
@commands.has_permissions(moderate_members=True)
async def warn(ctx, usuario: discord.Member = None, *, motivo: str = None):
    if not ctx.guild:
        return await ctx.send("❌ Este comando solo funciona dentro del servidor.")
    if not usuario or not motivo:
        return await ctx.send("⚠️ Uso correcto: `!warn @usuario <motivo>`")
    if usuario == ctx.author:
        return await ctx.send("❌ No puedes advertirte a ti mismo.")

    uid = str(usuario.id)
    user_warns[uid] = user_warns.get(uid, 0) + 1
    numero = user_warns[uid]
    guardar_json("user_warns.json", user_warns)


    embed = discord.Embed(
        title="⚠️ Advertencia Emitida",
        description=(
            f"👤 **Usuario:** {usuario.mention}\n"
            f"🛑 **Advertido por:** {ctx.author.mention}\n"
            f"📄 **Motivo:** {motivo}\n"
            f"📊 **Advertencia número:** `{numero}`"
        ),
        color=discord.Color.orange(),
        timestamp=datetime.now()
    )

    if numero == 1:
        embed.color = discord.Color.yellow()
    elif numero == 2:
        embed.color = discord.Color.orange()
    elif numero >= 3:
        embed.color = discord.Color.red()

    embed.set_footer(text="Sistema de Moderación • Spain Community Security")

    try:
        await usuario.send(
            embed=discord.Embed(
                title="⚠️ Has sido advertido",
                description=(
                    f"Has recibido una advertencia en **{ctx.guild.name}**.\n\n"
                    f"**Motivo:** {motivo}\n"
                    f"**Número de advertencias:** {numero}"
                ),
                color=embed.color
            )
        )
        await ctx.send(f"✅ {usuario.mention} ha recibido una advertencia por DM.")
    except discord.Forbidden:
        await ctx.send(f"⚠️ No se pudo enviar la advertencia por DM a {usuario.mention}.")

    await ctx.send(embed=embed)

    log = embed.copy()
    log.title = "📋 Registro de Advertencia"
    canal = bot.get_channel(1433213664646660179)
    if canal:
        await canal.send(embed=log)

    if numero >= 3:
        try:
            await usuario.timeout(timedelta(minutes=30))
            await ctx.send(f"🚨 {usuario.mention} ha sido silenciado 30 minutos por acumular 3 advertencias.")
        except discord.Forbidden:
            await ctx.send("⚠️ No tengo permisos para silenciar al usuario.")

    embed.set_thumbnail(url=ctx.guild.icon.url if ctx.guild.icon else None)
    embed.set_footer(
        text=f"Solicitado por {ctx.author.display_name} • Spain Community Security",
        icon_url=ctx.author.avatar.url if ctx.author.avatar else None
    )

    await ctx.send(embed=embed)

@bot.command()
async def ban(ctx, usuario: discord.Member = None, *, razon: str = None):
    if not ctx.author.guild_permissions.ban_members:
        return await ctx.send("❌ No tienes permisos para usar este comando.")
    if not usuario or not razon:
        return await ctx.send("⚠️ Uso correcto: `!ban <usuario> <razón>`")
    
    await usuario.ban(reason=razon)
    
    embed = discord.Embed(
        title="🔨 Usuario Baneado",
        description=f"{usuario.mention} fue baneado.\n**Razón:** {razon}",
        color=discord.Color.red()
    )
    await ctx.send(embed=embed)

@bot.command()
async def rules(ctx):
    """Muestra las reglas para el trade con MM."""
    embed = discord.Embed(
        title="🤝 Reglas para el Trade con MM",
        description=(
            "🔒 **Normas obligatorias durante el trade:**\n\n"
            "• No pueden salir de su base a menos que el MM lo autorice.\n"
            "• Mantener siempre la base cerrada y solo abrirla con permiso del MM.\n"
            "• Si el MM nota algo sospechoso, el trade será cancelado.\n"
            "• Al entregar los objetos, se pedirá una foto como prueba.\n"
            "• Después de la foto, deberán salir casi de inmediato para evitar robos.\n"
            "• No se permite el uso de capa de invisibilidad u otros ítems parecidos.\n"
            "• Al final, confirmen sus usuarios para verificar identidad.\n\n"
            "‼️ **Gracias por su comprensión** ‼️"
        ),
        color=discord.Color.red(),
        timestamp=datetime.now()
    )

    embed.set_footer(text="Sistema de Seguridad • Spain Security")
    await ctx.send(embed=embed)

@bot.command()
async def kick(ctx, usuario: discord.Member = None, *, razon: str = None):
    if not ctx.author.guild_permissions.kick_members:
        return await ctx.send("❌ No tienes permisos para usar este comando.")
    if not usuario or not razon:
        return await ctx.send("⚠️ Uso correcto: `!kick <usuario> <razón>`")
    
    await usuario.kick(reason=razon)
    
    embed = discord.Embed(
        title="👢 Usuario Expulsado",
        description=f"{usuario.mention} fue expulsado.\n**Razón:** {razon}",
        color=discord.Color.red()
    )
    await ctx.send(embed=embed)


@bot.command()
async def ping(ctx):
    """Muestra la latencia del bot."""
    latency = round(bot.latency * 1000)
    await ctx.send(f"🏓 Pong! Latencia: `{latency}ms`")


start_time = datetime.now()

@bot.command()
async def uptime(ctx):
    """Muestra hace cuánto tiempo el bot está activo."""
    delta = datetime.now() - start_time
    horas, resto = divmod(int(delta.total_seconds()), 3600)
    minutos, segundos = divmod(resto, 60)
    await ctx.send(f"⏱️ El bot lleva activo hace `{horas}h {minutos}m {segundos}s`")


@bot.command()
@commands.has_permissions(manage_messages=True)
async def announce(ctx, *, mensaje: str = None):
    """Envía un anuncio en formato embed y borra el mensaje del usuario."""
    if not mensaje:
        return await ctx.send("⚠️ Uso correcto: `!announce <mensaje>`")

    await ctx.message.delete()

    embed = discord.Embed(
        title="📢 Anuncio Importante",
        description=mensaje,
        color=discord.Color.gold(),
        timestamp=datetime.now()
    )
    embed.set_footer(
        text=f"Anuncio de {ctx.author.display_name}",
        icon_url=ctx.author.avatar.url if ctx.author.avatar else None
    )

    await ctx.send(embed=embed)


@bot.command()
@commands.has_permissions(manage_channels=True)
async def tickets(ctx):
    """Muestra la cantidad total de tickets abiertos."""
    abiertos = [c for c in ctx.guild.channels if c.name.startswith("ticket-")]
    await ctx.send(f"🎟️ Hay **{len(abiertos)}** tickets abiertos actualmente.")


@bot.command()
@commands.has_permissions(manage_channels=True)
async def closeticket(ctx):
    """Cierra un ticket o canal de middleman."""
    nombre = ctx.channel.name
    if nombre.startswith("ticket-") or nombre.startswith("mm-"):
        await ctx.send("✅ Este canal se cerrará en 5 segundos...")
        await asyncio.sleep(5)
        await ctx.channel.delete()
    else:
        await ctx.send("❌ Este canal no es un ticket.")



@bot.command()
@commands.has_permissions(moderate_members=True)
async def warns(ctx, usuario: discord.Member = None):
    """Muestra las advertencias de un usuario."""
    if not usuario:
        return await ctx.send("⚠️ Uso correcto: `!warns @usuario`")

    uid = str(usuario.id)
    cantidad = user_warns.get(uid, 0)
    await ctx.send(f"👮 {usuario.mention} tiene **{cantidad}** advertencias registradas.")


@bot.command()
@commands.has_permissions(moderate_members=True)
async def removewarn(ctx, usuario: discord.Member = None):
    """Elimina una advertencia a un usuario."""
    if not usuario:
        return await ctx.send("⚠️ Uso correcto: `!removewarn @usuario`")

    uid = str(usuario.id)
    if uid not in user_warns or user_warns[uid] == 0:
        return await ctx.send(f"✅ {usuario.mention} no tiene advertencias registradas.")

    user_warns[uid] -= 1
    guardar_json("user_warns.json", user_warns)

    await ctx.send(
        f"✅ Se eliminó **1 advertencia** a {usuario.mention}. "
        f"Ahora tiene `{user_warns[uid]}` advertencias."
    )

@bot.command()
async def mute(ctx, usuario: discord.Member = None, minutos: int = None):
    if not ctx.author.guild_permissions.moderate_members:
        return await ctx.send("❌ No tienes permisos para usar este comando.")
    if not usuario or not minutos:
        return await ctx.send("⚠️ Uso correcto: `!mute <usuario> <minutos>`")
    if usuario == ctx.author:
        return await ctx.send("❌ No puedes silenciarte a ti mismo.")
    
    timeout = utcnow() + timedelta(minutes=minutos)
    await usuario.edit(timed_out_until=timeout)
    mutes[str(usuario.id)] = {"hasta": timeout.isoformat()}
    guardar_json("mutes.json", mutes)
    
    embed = discord.Embed(
        title="🔇 Usuario Silenciado",
        description=f"{usuario.mention} ha sido silenciado por {minutos} minutos.",
        color=discord.Color.red()
    )
    await ctx.send(embed=embed)
    await enviar_log(bot, embed)


@bot.command()
async def unmute(ctx, usuario: discord.Member = None):
    if not ctx.author.guild_permissions.moderate_members:
        return await ctx.send("❌ No tienes permisos para usar este comando.")
    if not usuario:
        return await ctx.send("⚠️ Uso correcto: `!unmute <usuario>`")
    
    await usuario.edit(timed_out_until=None)
    if str(usuario.id) in mutes:
        del mutes[str(usuario.id)]
        guardar_json("mutes.json", mutes)
    
    embed = discord.Embed(
        title="🔈 Usuario Desilenciado",
        description=f"{usuario.mention} ya puede hablar nuevamente.",
        color=discord.Color.green()
    )
    await ctx.send(embed=embed)
    await enviar_log(bot, embed)


@bot.command()
async def clear(ctx, cantidad: int = None):
    if not ctx.author.guild_permissions.manage_messages:
        return await ctx.send("❌ No tienes permisos para usar este comando.")
    if not cantidad:
        return await ctx.send("⚠️ Uso correcto: `!clear <cantidad>`")
    await ctx.channel.purge(limit=cantidad)
    await ctx.send(f"🧹 Se borraron {cantidad} mensajes.", delete_after=5)

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    ahora = time.time()
    uid = message.author.id
    user_messages.setdefault(uid, [])
    user_messages[uid] = [t for t in user_messages[uid] if ahora - t < 5]
    user_messages[uid].append(ahora)
    if len(user_messages[uid]) > 5:
        await message.delete()
        await message.channel.send(f"🚫 {message.author.mention}, estás enviando mensajes demasiado rápido.", delete_after=5)
        return


    contenido = re.sub(r'[^a-zA-Z]', '', message.content.lower())

    message_count[message.channel.id] += 1
    if message.channel.id == CANAL_SEGURIDAD_ID and message_count[message.channel.id] >= 20:
        message_count[message.channel.id] = 0
        embed = discord.Embed(
            title="⚠️ Seguridad en Trades",
            description=(
                "**Recuerda usar un MM oficial antes de tradear para evitar scams.**\n\n"
                "👉 **Info aquí:** <#1432465781081374761>\n"
                "👉 **Solicita un MM oficial aquí:** <#1432465781081374761>\n\n"
                "🛡️ Spain Community Security • Evita ser estafado 💬"
            ),
            color=discord.Color.yellow()
        )
        embed.set_footer(text="Spain Community Security • Evita ser estafado")
        await message.channel.send(embed=embed)

    await bot.process_commands(message)


@bot.event
async def on_ready():
    bot.add_view(MMView())
    bot.add_view(TicketButtons(usuario=None))
    
    print(f"✅ Bot conectado como {bot.user}")

    from datetime import timezone
    ahora = datetime.now(timezone.utc)
    for uid, data in list(mutes.items()):
        hasta = datetime.fromisoformat(data["hasta"])
        if hasta > ahora:
            miembro = bot.get_guild(GUILD_ID).get_member(int(uid))
            if miembro:
                await miembro.edit(timed_out_until=hasta)
        else:
            del mutes[uid]
    guardar_json("mutes.json", mutes)

    canal_mm = bot.get_channel(CANAL_MM_ID)
    if canal_mm:
        embed = discord.Embed(
            title="💰 MM OFICIALES",
            description=(
                "**MMs disponibles:**\n\n"
                "🔹 <@&1432467312996253846>\n"
                "🔹 <@&1432467351814803619>\n"
                "🔹 <@&1432467312996253846>\n"
                "🔹 <@&1432467351814803619>\n"
                "🔹 <@&1455877891224113214>\n\n"
                "👇 Selecciona el MM correspondiente al valor de tu trade"
            ),
            color=discord.Color.gold()
        )
        embed.set_footer(text="Sistema de MM • Spain Security")

        await canal_mm.send(embed=embed, view=MMView())

@bot.command()
@commands.has_permissions(manage_channels=True)
async def lock(ctx):
    """Bloquea el canal actual para que nadie pueda escribir (solo admins o mods)."""
    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = False
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    await ctx.send("🔒 Canal bloqueado. Solo administradores o moderadores pueden escribir.")

@bot.command()
@commands.has_permissions(manage_channels=True)
async def unlock(ctx):
    """Desbloquea el canal actual para que todos puedan escribir nuevamente."""
    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = True
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    await ctx.send("🔓 Canal desbloqueado. Todos los usuarios pueden escribir nuevamente.")


@bot.command()
@commands.has_permissions(administrator=True)
async def userinfo(ctx, usuario: discord.Member = None):
    """Muestra información detallada de un usuario (solo administradores)."""
    usuario = usuario or ctx.author
    embed = discord.Embed(
        title=f"🧑 Información de {usuario.display_name}",
        color=discord.Color.blurple(),
        timestamp=datetime.now()
    )
    embed.add_field(name="🆔 ID", value=usuario.id)
    embed.add_field(name="📅 Cuenta creada", value=usuario.created_at.strftime("%d/%m/%Y %H:%M"))
    embed.add_field(name="📆 Entró al servidor", value=usuario.joined_at.strftime("%d/%m/%Y %H:%M"))
    roles = ', '.join([r.mention for r in usuario.roles if r.name != "@everyone"]) or "Ninguno"
    embed.add_field(name="🎭 Roles", value=roles, inline=False)
    if usuario.activity:
        embed.add_field(name="🎮 Actividad", value=str(usuario.activity.name), inline=False)
    embed.set_thumbnail(url=usuario.avatar.url if usuario.avatar else None)
    embed.set_footer(text=f"Solicitado por {ctx.author.display_name}")
    await ctx.send(embed=embed)


@bot.command()
@commands.has_permissions(administrator=True)
async def serverinfo(ctx):
    """Muestra información detallada del servidor (solo administradores)."""
    guild = ctx.guild

    total_miembros = guild.member_count
    humanos = len([m for m in guild.members if not m.bot])
    bots = len([m for m in guild.members if m.bot])
    online = len([m for m in guild.members if m.status != discord.Status.offline])

    total_canales = len(guild.channels)
    texto = len(guild.text_channels)
    voz = len(guild.voice_channels)
    categorias = len(guild.categories)

    roles = len(guild.roles)
    emojis = len(guild.emojis)
    stickers = len(guild.stickers)

    boosts = guild.premium_subscription_count
    boost_level = guild.premium_tier
    boosters = [b.mention for b in guild.premium_subscribers] if guild.premium_subscribers else []

    region = str(guild.preferred_locale).upper()
    verif_level = str(guild.verification_level).capitalize()

    creado = guild.created_at.strftime("%d/%m/%Y %H:%M:%S")

    embed = discord.Embed(
        title=f"🏰 Información Completa del Servidor: {guild.name}",
        color=discord.Color.green(),
        timestamp=datetime.now()
    )

    embed.set_thumbnail(url=guild.icon.url if guild.icon else None)
    if guild.banner:
        embed.set_image(url=guild.banner.url)

    embed.add_field(name="🆔 ID del Servidor", value=guild.id)
    embed.add_field(name="👑 Propietario", value=guild.owner.mention if guild.owner else "Desconocido")
    embed.add_field(name="📅 Creado el", value=creado, inline=False)

    embed.add_field(
        name="👥 Miembros",
        value=(
            f"**Total:** {total_miembros}\n"
            f"**Humanos:** {humanos}\n"
            f"**Bots:** {bots}\n"
            f"**Conectados:** {online}"
        ),
        inline=True
    )

    embed.add_field(
        name="💬 Canales",
        value=(
            f"**Total:** {total_canales}\n"
            f"📝 Texto: {texto}\n"
            f"🔊 Voz: {voz}\n"
            f"📁 Categorías: {categorias}"
        ),
        inline=True
    )

    embed.add_field(
        name="🎭 Roles y Emojis",
        value=(
            f"**Roles:** {roles}\n"
            f"**Emojis:** {emojis}\n"
            f"**Stickers:** {stickers}"
        ),
        inline=True
    )

    embed.add_field(
        name="🚀 Boosts",
        value=(
            f"**Nivel:** {boost_level}\n"
            f"**Boosts:** {boosts}\n"
            f"**Boosters:** {', '.join(boosters) if boosters else 'Ninguno'}"
        ),
        inline=False
    )

    embed.add_field(name="🌎 Región", value=region)
    embed.add_field(name="🛡️ Nivel de verificación", value=verif_level)

    embed.set_footer(
        text=f"Solicitado por {ctx.author.display_name} • Spain Community Security",
        icon_url=ctx.author.avatar.url if ctx.author.avatar else None
    )

    await ctx.send(embed=embed)

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ No tienes permisos para usar este comando.", delete_after=5)
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("⚠️ Faltan argumentos en el comando.", delete_after=5)
    else:
        raise error

bot.run(TOKEN)
