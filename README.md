# Superteam Malaysia Telegram Gatekeeper Bot

A production-ready Telegram bot for managing group join requests with admin approval workflow.

## Features

- **Join Request Management**: Automatically handles new member join requests
- **Admin Authentication**: Strict permission checks for all admin operations
- **Data Persistence**: SQLite database for reliable data storage
- **Privacy Protection**: Graceful handling of users who haven't started the bot
- **Concurrency Safe**: Threading locks prevent database locking issues
- **User-Friendly Interface**: Interactive buttons and clear instructions

## Security Features

### 1. Admin Authentication
All admin commands (`/approve`, `/reject`, `/list`) and callback buttons are protected by strict permission checks:
```python
@admin_only
def admin_command(update, context):
    # Only ADMIN_ID can execute this
```

### 2. Data Persistence
- SQLite database with proper connection management
- Thread-safe operations using `threading.Lock()`
- Automatic database initialization on startup

### 3. Privacy Barrier
- Try-except blocks for all private message attempts
- Graceful handling of `Forbidden` errors when users haven't started the bot
- Clear logging for debugging without exposing sensitive data

## Environment Variables

Create a `.env` file or set these environment variables:

```bash
export TOKEN="your_bot_token_from_botfather"
export ADMIN_ID="your_telegram_user_id"
```

### How to get your Telegram ID

1. Message [@userinfobot](https://t.me/userinfobot) on Telegram
2. It will reply with your User ID

## Setup Instructions

### 1. Enable Join Requests in Your Group

1. Add [@BotFather](https://t.me/BotFather) and create a new bot
2. Save the token provided
3. Add your bot to your Telegram group
4. Go to Group Settings → Permissions → Enable "Approve New Members"
5. Set the bot as an administrator with "Add New Members" permission

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the Bot

```bash
export TOKEN="your_bot_token"
export ADMIN_ID="your_telegram_id"
python main.py
```

## Usage

### For Users

1. Click the group invitation link
2. The bot will send a private message requesting:
   - Name
   - Skills (development/design/content, etc.)
   - Solana wallet address
3. Submit the introduction
4. Wait for admin approval

### For Admins

#### Commands

- `/approve [user_id]` - Approve a join request
- `/reject [user_id]` - Reject a join request
- `/list` - View all pending requests

#### Button Actions

When a user submits their introduction, you'll receive a message with:
- User details
- Their introduction
- **Approve** and **Reject** buttons

Click the buttons for quick actions, or use commands for batch processing.

## Database Schema

The bot uses SQLite with the following schema:

```sql
CREATE TABLE join_requests (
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
);
```

## File Structure

```
telegram_gatekeeper_bot/
├── main.py           # Main bot code
├── requirements.txt  # Python dependencies
├── bot.db           # SQLite database (auto-created)
└── README.md        # This file
```

## Troubleshooting

### Bot doesn't send private messages
- User must click "Start" in the bot's private chat first
- Check logs for `Forbidden` errors

### Database is locked
- The bot uses threading locks to prevent this
- If it occurs, restart the bot

### Admin commands don't work
- Verify `ADMIN_ID` is set correctly
- Check that your Telegram ID matches exactly

## License

MIT License - Feel free to use and modify for your own projects.

## Support

For issues or questions, please contact the Superteam Malaysia admin team.
