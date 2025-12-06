# Erica Chatbot UI

This directory contains the Chainlit-based chatbot interface for Erica.

## Overview

The chatbot UI provides an interactive web interface to communicate with Erica. Currently, it's running in demo mode and will be connected to the query system and knowledge graph in future updates.

## Features

- 🎨 Modern, user-friendly chat interface
- 💬 Real-time message handling
- 📝 Session management
- 🔄 Chat history and resume capability
- 🚀 Fast and responsive

## Quick Start

### Option 1: Using the launch script (Recommended)

```bash
python run_chatbot.py
```

### Option 2: Using Chainlit directly

```bash
chainlit run src/ui/chainlit_app.py
```

### Option 3: With auto-reload for development

```bash
chainlit run src/ui/chainlit_app.py -w
```

The `-w` flag enables watch mode, which automatically restarts the server when you make changes to the code.

## Usage

1. Start the chatbot using one of the methods above
2. Your browser will automatically open to `http://localhost:8000`
3. Start chatting with Erica!

## Project Structure

```
src/ui/
├── __init__.py          # Package initialization
├── chainlit_app.py      # Main Chainlit application
└── README.md            # This file
```

## Configuration

You can customize the Chainlit application by creating a `.chainlit` directory in the project root with configuration files:

- `config.toml` - Main configuration file
- Custom themes and styling

See [Chainlit documentation](https://docs.chainlit.io/) for more details.

## Future Enhancements

- [ ] Connect to the knowledge graph query system
- [ ] Add streaming responses
- [ ] Implement conversation history persistence
- [ ] Add user authentication
- [ ] Support for file uploads (PDFs, documents)
- [ ] Multi-modal interactions (images, audio)
- [ ] Custom themes and branding

## Development

To modify the chatbot behavior, edit `chainlit_app.py`:

- `@cl.on_chat_start` - Called when a new chat session starts
- `@cl.on_message` - Handles incoming user messages
- `@cl.on_chat_end` - Called when a chat session ends
- `@cl.on_chat_resume` - Called when resuming a previous chat

## Troubleshooting

### Port already in use

If port 8000 is already in use, you can specify a different port:

```bash
chainlit run src/ui/chainlit_app.py --port 8080
```

### Chainlit not found

Make sure Chainlit is installed:

```bash
pip install chainlit>=1.0.0
```

Or install all project dependencies:

```bash
pip install -r requirements.txt
```

## Resources

- [Chainlit Documentation](https://docs.chainlit.io/)
- [Chainlit GitHub](https://github.com/Chainlit/chainlit)
- [Chainlit Examples](https://docs.chainlit.io/examples/cookbook)
