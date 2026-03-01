import os
import logging
import sqlite3
import threading
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ChatJoinRequestHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)
from telegram.error import Forbidden

# ==================== 配置 ====================
TOKEN = os.getenv('TOKEN')
ADMIN_ID = int(os.getenv('ADMIN_ID', '0'))  # 管理员 Telegram ID

# ==================== 日志配置 ====================
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ==================== 数据库锁（并发优化）====================
db_lock = threading.Lock()

# ==================== 数据库初始化 ====================
def init_db():
    """初始化 SQLite 数据库"""
    with db_lock:
        conn = sqlite3.connect('bot.db', check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS join_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                first_name TEXT,
                last_name TEXT,
                chat_id INTEGER NOT NULL,
                introduction TEXT,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    logger.info("Database initialized")

def save_join_request(user_id, username, first_name, last_name, chat_id, introduction=None):
    """保存入群申请"""
    with db_lock:
        conn = sqlite3.connect('bot.db', check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO join_requests 
            (user_id, username, first_name, last_name, chat_id, introduction, status, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 'pending', CURRENT_TIMESTAMP)
        ''', (user_id, username, first_name, last_name, chat_id, introduction))
        
        conn.commit()
        conn.close()

def update_introduction(user_id, introduction):
    """更新用户自我介绍"""
    with db_lock:
        conn = sqlite3.connect('bot.db', check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE join_requests 
            SET introduction = ?, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ? AND status = 'pending'
        ''', (introduction, user_id))
        
        conn.commit()
        conn.close()

def get_pending_request(user_id):
    """获取待处理的申请"""
    with db_lock:
        conn = sqlite3.connect('bot.db', check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM join_requests 
            WHERE user_id = ? AND status = 'pending'
            ORDER BY created_at DESC LIMIT 1
        ''', (user_id,))
        
        result = cursor.fetchone()
        conn.close()
        return result

def update_request_status(user_id, status):
    """更新申请状态"""
    with db_lock:
        conn = sqlite3.connect('bot.db', check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE join_requests 
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ? AND status = 'pending'
        ''', (status, user_id))
        
        conn.commit()
        conn.close()

def get_request_by_id(request_id):
    """通过 ID 获取申请"""
    with db_lock:
        conn = sqlite3.connect('bot.db', check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM join_requests WHERE id = ?
        ''', (request_id,))
        
        result = cursor.fetchone()
        conn.close()
        return result

# ==================== 权限检查装饰器 ====================
def admin_only(func):
    """管理员权限检查装饰器"""
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if user.id != ADMIN_ID:
            if update.callback_query:
                await update.callback_query.answer("❌ No permission", show_alert=True)
            elif update.message:
                await update.message.reply_text("❌ You do not have permission to use this command.")
            logger.warning(f"Unauthorized access attempt by user {user.id}")
            return
        return await func(update, context)
    return wrapper

# ==================== 处理器 ====================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """处理 /start 命令"""
    user = update.effective_user
    
    welcome_text = (
        f"👋 Hello {user.first_name}!\n\n"
        "Welcome to Superteam Malaysia Gatekeeper Bot.\n\n"
        "📝 If you are applying to join the group, please send your self-introduction directly here.\n\n"
        "Your introduction should include:\n"
        "• Your name\n"
        "• Your skills (development/design/content, etc.)\n"
        "• Your Solana wallet address\n\n"
        "The admin will review your application shortly."
    )
    
    await update.message.reply_text(welcome_text)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """处理 /help 命令"""
    help_text = (
        "📋 Available Commands:\n\n"
        "/start - Start the bot\n"
        "/help - Show this help message\n\n"
        "Admin Commands:\n"
        "/approve [user_id] - Approve a join request\n"
        "/reject [user_id] - Reject a join request\n"
        "/list - List all pending requests"
    )
    await update.message.reply_text(help_text)

async def handle_chat_join_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """处理入群申请"""
    join_request = update.chat_join_request
    user = join_request.from_user
    chat = join_request.chat
    
    logger.info(f"New join request from user {user.id} ({user.username}) for chat {chat.id}")
    
    # 保存申请到数据库
    save_join_request(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        chat_id=chat.id
    )
    
    # 向用户发送私信引导（带异常处理）
    try:
        keyboard = [[InlineKeyboardButton("📝 Send Self-Introduction", callback_data=f"intro_{chat.id}")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        intro_message = (
            "🎉 Welcome to Superteam Malaysia!\n\n"
            "To complete the verification, please send a self-introduction including:\n\n"
            "• Your name\n"
            "• Your skills (development/design/content, etc.)\n"
            "• Your Solana wallet address\n\n"
            "Click the button below or reply directly to this message."
        )
        
        await context.bot.send_message(
            chat_id=user.id,
            text=intro_message,
            reply_markup=reply_markup
        )
        logger.info(f"Sent intro request to user {user.id}")
        
    except Forbidden as e:
        logger.error(f"Cannot send message to user {user.id}: User has not started the bot. Error: {e}")
    except Exception as e:
        logger.error(f"Failed to send message to user {user.id}: {e}")

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """处理按钮回调"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    user = query.from_user
    
    if data.startswith("intro_"):
        chat_id = int(data.split("_")[1])
        await query.edit_message_text(
            "📝 Please send your self-introduction including:\n\n"
            "• Your name\n"
            "• Your skills (development/design/content, etc.)\n"
            "• Your Solana wallet address\n\n"
            "Reply directly to this message."
        )

async def handle_private_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """处理私信"""
    user = update.effective_user
    message = update.message
    
    # 检查是否有待处理的申请
    pending = get_pending_request(user.id)
    
    if pending and not message.text.startswith('/'):
        # 保存自我介绍
        introduction = message.text
        update_introduction(user.id, introduction)
        
        # 通知用户已收到
        await message.reply_text(
            "✅ Received your self-introduction!\n\n"
            "Please wait patiently for the admin to review. "
            "You will be automatically approved once verified."
        )
        
        # 转发给管理员
        if ADMIN_ID:
            keyboard = [
                [
                    InlineKeyboardButton("✅ Approve", callback_data=f"approve_{user.id}"),
                    InlineKeyboardButton("❌ Reject", callback_data=f"reject_{user.id}")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            admin_message = (
                f"📋 New Join Request\n\n"
                f"User: {user.first_name} (@{user.username or 'N/A'})\n"
                f"ID: {user.id}\n\n"
                f"Introduction:\n{introduction}\n\n"
                f"Reply /approve {user.id} to approve\n"
                f"Reply /reject {user.id} to reject"
            )
            
            try:
                await context.bot.send_message(
                    chat_id=ADMIN_ID,
                    text=admin_message,
                    reply_markup=reply_markup
                )
                logger.info(f"Forwarded intro from user {user.id} to admin")
            except Exception as e:
                logger.error(f"Failed to notify admin: {e}")
    else:
        # 没有待处理申请，提示用户先申请入群
        await message.reply_text(
            "⚠️ You don't have any pending join requests.\n\n"
            "Please click the group invitation link to request joining first, "
            "and I will automatically send you a verification message."
        )

@admin_only
async def approve_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """管理员批准命令"""
    if not context.args:
        await update.message.reply_text("Usage: /approve [user_id]")
        return
    
    try:
        target_user_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ user_id must be a number")
        return
    
    # 获取申请信息
    pending = get_pending_request(target_user_id)
    
    if not pending:
        await update.message.reply_text("❌ No pending request found for this user")
        return
    
    chat_id = pending[5]  # chat_id 字段
    
    try:
        # 批准入群
        await context.bot.approve_chat_join_request(
            chat_id=chat_id,
            user_id=target_user_id
        )
        
        # 更新数据库状态
        update_request_status(target_user_id, 'approved')
        
        # 通知用户
        await context.bot.send_message(
            chat_id=target_user_id,
            text="🎉 Congratulations! Your join request has been approved. Welcome to Superteam Malaysia!"
        )
        
        await update.message.reply_text(f"✅ Approved user {target_user_id}")
        logger.info(f"Approved join request for user {target_user_id}")
        
    except Exception as e:
        logger.error(f"Failed to approve user {target_user_id}: {e}")
        await update.message.reply_text(f"❌ Approval failed: {str(e)}")

@admin_only
async def reject_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """管理员拒绝命令"""
    if not context.args:
        await update.message.reply_text("Usage: /reject [user_id]")
        return
    
    try:
        target_user_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ user_id must be a number")
        return
    
    # 更新数据库状态
    pending = get_pending_request(target_user_id)
    
    if not pending:
        await update.message.reply_text("❌ No pending request found for this user")
        return
    
    update_request_status(target_user_id, 'rejected')
    
    # 通知用户
    await context.bot.send_message(
        chat_id=target_user_id,
        text="❌ Sorry, your join request has been rejected. Please contact admin if you have questions."
    )
    
    await update.message.reply_text(f"✅ Rejected user {target_user_id}")
    logger.info(f"Rejected join request for user {target_user_id}")

@admin_only
async def list_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """查看待处理申请列表"""
    with db_lock:
        conn = sqlite3.connect('bot.db', check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, user_id, username, first_name, introduction, created_at 
            FROM join_requests 
            WHERE status = 'pending'
            ORDER BY created_at DESC
        ''')
        
        results = cursor.fetchall()
        conn.close()
    
    if not results:
        await update.message.reply_text("📭 No pending join requests")
        return
    
    text = f"📋 Pending Requests ({len(results)} total):\n\n"
    
    for row in results:
        request_id, user_id, username, first_name, intro, created_at = row
        text += f"ID: {user_id} | @{username or 'N/A'} | {first_name}\n"
        text += f"Time: {created_at}\n"
        text += f"Intro: {intro[:50] if intro else 'Not submitted'}...\n"
        text += f"Cmd: /approve {user_id} or /reject {user_id}\n\n"
    
    await update.message.reply_text(text)

@admin_only
async def admin_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """处理管理员的按钮回调"""
    query = update.callback_query
    data = query.data
    
    if data.startswith("approve_"):
        target_user_id = int(data.split("_")[1])
        
        # 获取申请信息
        pending = get_pending_request(target_user_id)
        
        if not pending:
            await query.answer("❌ Request already processed or not found", show_alert=True)
            return
        
        chat_id = pending[5]
        
        try:
            # 批准入群
            await context.bot.approve_chat_join_request(
                chat_id=chat_id,
                user_id=target_user_id
            )
            
            # 更新数据库状态
            update_request_status(target_user_id, 'approved')
            
            # 通知用户
            await context.bot.send_message(
                chat_id=target_user_id,
                text="🎉 Congratulations! Your join request has been approved. Welcome to Superteam Malaysia!"
            )
            
            await query.edit_message_text(
                query.message.text + "\n\n✅ Approved"
            )
            logger.info(f"Approved join request for user {target_user_id} via callback")
            
        except Exception as e:
            logger.error(f"Failed to approve user {target_user_id}: {e}")
            await query.answer(f"❌ Approval failed: {str(e)}", show_alert=True)
    
    elif data.startswith("reject_"):
        target_user_id = int(data.split("_")[1])
        
        # 更新数据库状态
        update_request_status(target_user_id, 'rejected')
        
        # 通知用户
        await context.bot.send_message(
            chat_id=target_user_id,
            text="❌ Sorry, your join request has been rejected. Please contact admin if you have questions."
        )
        
        await query.edit_message_text(
            query.message.text + "\n\n❌ Rejected"
        )
        logger.info(f"Rejected join request for user {target_user_id} via callback")

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """错误处理器"""
    logger.error(f"Update {update} caused error {context.error}")

# ==================== 主函数 ====================

def main():
    """启动机器人"""
    # 初始化数据库
    init_db()
    
    if not TOKEN:
        logger.error("TOKEN environment variable not set!")
        return
    
    if not ADMIN_ID:
        logger.warning("ADMIN_ID not set! Admin features will not work.")
    
    # 创建应用
    application = Application.builder().token(TOKEN).build()
    
    # 添加处理器
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("approve", approve_command))
    application.add_handler(CommandHandler("reject", reject_command))
    application.add_handler(CommandHandler("list", list_command))
    
    application.add_handler(ChatJoinRequestHandler(handle_chat_join_request))
    application.add_handler(CallbackQueryHandler(handle_callback, pattern="^intro_"))
    application.add_handler(CallbackQueryHandler(admin_callback_handler, pattern="^(approve_|reject_)"))
    
    # 私信处理器（放在最后，作为默认处理器）
    application.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, handle_private_message))
    
    # 错误处理器
    application.add_error_handler(error_handler)
    
    logger.info("Bot started with security enhancements!")
    
    # 启动轮询
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
