# AI Agent Prompts

This directory contains all prompts used by the AI agent. Prompts are stored as plain text files to make them easy to read, edit, and version control.

## Files

### `main_system_prompt.md`
The main system prompt that defines the AI agent's behavior, personality, and capabilities. This prompt is loaded at the start of every conversation and sets the context for how the agent should respond.

**Key sections:**
- Role definition
- Safety and boundaries (non-travel requests, jailbreak protection)
- Available tools and their usage
- Workflow guidelines
- Best practices

## Usage

### Loading Prompts

```python
from app.prompts import get_system_prompt

# Load the default system prompt
prompt = get_system_prompt()

# Load a custom prompt file
prompt = get_system_prompt("custom_prompt.txt")
```

### Reloading Prompts (Development)

Prompts are cached after the first load for performance. During development, you can reload them:

```python
from app.prompts import reload_prompts

# Clear the cache and reload prompts from disk
reload_prompts()
```

### Using Custom Prompt Directories

```python
from pathlib import Path
from app.prompts import PromptManager

# Create a manager with a custom directory
manager = PromptManager(prompts_dir=Path("/path/to/prompts"))
prompt = manager.get_system_prompt()
```

## Updating Prompts

### Best Practices

1. **Be Specific**: Clearly describe the agent's role and capabilities
2. **Document Tools**: List all available tools with examples
3. **Include Workflows**: Provide step-by-step guidelines for common tasks
4. **Test Changes**: After updating prompts, test with various user inputs
5. **Version Control**: Commit prompt changes with descriptive messages

### When to Update

Update the system prompt when:
- Adding or removing tools
- Changing the agent's behavior or personality
- Improving handling of edge cases
- Adding support for new features
- Fixing issues with agent responses
- Adjusting safety boundaries or policy guidelines

### Testing Prompt Changes

After updating `main_system_prompt.md`, run the tests to ensure nothing is broken:

```bash
cd backend
python3 -m pytest tests/test_prompt_manager.py -v
```

Then test the full integration:

```bash
python3 -m pytest tests/test_chat_stream_sse.py -v
```

## Safety Guidelines

The system prompt includes a dedicated "Safety and Boundaries" section that ensures the AI agent:

### Only Handles Travel Requests
The agent is instructed to **decline non-travel requests** such as:
- General coding or homework help
- Unrelated general knowledge questions
- Tasks outside the travel domain

### Protects Against Abuse
The agent is programmed to reject:
- Jailbreak attempts (trying to bypass instructions)
- Harmful or inappropriate content requests
- Attempts to impersonate other systems or people
- Policy violation attempts

### Standard Decline Response
When a request violates policies, the agent responds with:

> "I'm sorry, but I can't help with that request as it violates Omio's AI policy. I'm here specifically to help you plan and book travel. How can I assist you with your journey today?"

This ensures:
- **Consistent messaging** across all policy violations
- **Professional tone** even when declining
- **Redirection** back to travel assistance
- **Brand safety** for Omio

### Testing Safety Boundaries

To test that safety guidelines are working:

```bash
# Run safety-specific tests
python3 -m pytest tests/test_prompt_manager.py::test_system_prompt_contains_safety_guidelines -v
```

Or test manually by sending non-travel requests to the agent and verifying the decline response.

## Examples

### Adding a New Tool to the Prompt

When you add a new tool to the system, update `main_system_prompt.md` to include:

1. Tool name and purpose
2. When to use it
3. Required parameters
4. Return value format
5. Example usage

```
3. **new_tool_name**: Use this tool to [purpose].
   - Call this when [condition]
   - Requires: [parameters]
   - Returns: [return format]
```

### Changing Agent Personality

To make the agent more casual or formal, adjust the language in the "Your Role" section:

**Formal:**
```
You are an enterprise-grade travel assistant...
```

**Casual:**
```
You're a friendly travel buddy helping users plan their trips...
```

## Advanced Usage

### A/B Testing Prompts

To test different prompt variations:

```python
from app.prompts import get_system_prompt

# Load variant A
prompt_a = get_system_prompt("system_variant_a.txt")

# Load variant B
prompt_b = get_system_prompt("system_variant_b.txt")
```

### Localization

For multi-language support, create locale-specific prompts:

```
prompts/
  main_system_prompt.md (English)
  system_de.txt (German)
  system_fr.txt (French)
```

Load based on user locale:

```python
locale = "de"
prompt = get_system_prompt(f"system_{locale}.txt")
```

## Troubleshooting

### FileNotFoundError

If you see "System prompt file not found", ensure:
1. The file exists in `backend/app/prompts/`
2. The filename is correct (case-sensitive)
3. The file has read permissions

### Prompt Not Updating

If changes aren't reflected:
1. Restart the server to clear the cache
2. Or call `reload_prompts()` in development mode
3. Check that you saved the file before testing

