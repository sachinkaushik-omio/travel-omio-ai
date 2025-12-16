# Typeahead/Autocomplete Integration

## Overview

This document describes the typeahead (autocomplete) feature integrated into the chat input of the Omio AI travel assistant. The feature provides real-time query suggestions as users type, powered by an external suggestions API.

## Architecture

### Components

1. **API Client** (`frontend/lib/api.ts`)
   - `fetchSuggestions(typedText: string): Promise<string[]>`
   - Handles HTTP requests to the suggestions API
   - Manages error handling and validation

2. **UI Component** (`frontend/components/chat/ChatWindow.tsx`)
   - Input field with debounced text monitoring
   - Dropdown suggestions UI
   - Keyboard and mouse interaction handlers
   - State management for suggestions and selection

### Data Flow

```
User Types → Debounce (500ms) → API Call → Parse Response → Display Dropdown
                                                ↓
User Selects → Update Input → Close Dropdown → Focus Input
```

## API Integration

### Endpoint

```
POST http://localhost:8080/suggestions
```

### Request Format

```json
{
  "typed_text": "weekend tr",
  "user_metadata": {
    "language": "en",
    "location": "London"
  }
}
```

### Response Format

```json
{
  "suggestions": [
    "Weekend trip",
    "Weekend train tickets",
    "Weekend travel deals",
    "Weekend trips from London"
  ]
}
```

### Headers

- `Content-Type: application/json`
- `X-API-Key: <your-api-key>`

### Error Handling

The integration gracefully handles errors:
- **422 Unprocessable Entity**: Logs detailed error information including request/response bodies
- **Network errors**: Fails silently, returns empty suggestions array
- **Missing configuration**: Logs warning, returns empty array
- **Empty input**: Skips API call entirely

## Configuration

### Environment Variables

Required variables in `frontend/.env.local`:

```env
# Main API
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000

# Suggestions API (Typeahead)
NEXT_PUBLIC_SUGGESTIONS_API_URL=http://localhost:8080/suggestions
NEXT_PUBLIC_SUGGESTIONS_API_KEY=<your-api-key-here>
```

### User Metadata

Currently hardcoded in `frontend/lib/api.ts` (lines 311-314):

```typescript
user_metadata: {
  language: "en",
  location: "London",
}
```

To customize, modify these values in the `fetchSuggestions()` function.

## Features

### 1. Debounced API Calls

- **Delay**: 500ms after user stops typing
- **Purpose**: Reduces unnecessary API calls during rapid typing
- **Implementation**: Uses `setTimeout` with cleanup on subsequent keystrokes

### 2. Keyboard Navigation

| Key | Action |
|-----|--------|
| `↓` (Down Arrow) | Navigate to next suggestion |
| `↑` (Up Arrow) | Navigate to previous suggestion |
| `Enter` | Select highlighted suggestion |
| `Escape` | Close dropdown |
| `Enter` (no selection) | Send message as normal |

### 3. Mouse Interaction

- **Hover**: Highlights suggestion under cursor
- **Click**: Selects suggestion and populates input
- **Click Outside**: Closes dropdown

### 4. Auto-Close Behavior

The dropdown automatically closes when:
- Input becomes empty (cleared or deleted)
- User sends a message
- User clicks outside the dropdown
- User presses Escape key
- No suggestions are returned from API

### 5. Visual Feedback

- **Loading State**: "Loading suggestions..." shown during API call
- **Selection Highlight**: Active suggestion has `bg-gray-700` background
- **Hover State**: Suggestions highlight on mouseover
- **Smooth Transitions**: CSS transitions on hover and selection

## UI Styling

### Dropdown Positioning

```css
position: absolute;
bottom: 100%; /* Appears above input */
left: 0;
right: 0;
margin-bottom: 0.25rem;
z-index: 50;
```

### Theme Colors

Matches existing dark theme:
- Background: `bg-gray-800`
- Border: `border-gray-700`
- Text: `text-gray-300`
- Selected/Hover: `bg-gray-700 text-white`

### Responsive Design

- Full width on mobile (`left-0 right-0`)
- Max height with scroll (`max-h-60 overflow-y-auto`)
- Rounded corners (`rounded-lg`)
- Shadow for depth (`shadow-lg`)

## Code Structure

### State Management

```typescript
// Suggestions data
const [suggestions, setSuggestions] = useState<string[]>([]);

// UI state
const [showSuggestions, setShowSuggestions] = useState(false);
const [loadingSuggestions, setLoadingSuggestions] = useState(false);

// Selection state
const [selectedSuggestionIndex, setSelectedSuggestionIndex] = useState(-1);

// Refs
const debounceTimerRef = useRef<NodeJS.Timeout | null>(null);
const dropdownRef = useRef<HTMLDivElement>(null);
```

### Key Functions

#### `fetchSuggestionsDebounced(text: string)`

Debounces API calls and manages suggestion state:

```typescript
const fetchSuggestionsDebounced = useCallback((text: string) => {
  // Clear previous timer
  if (debounceTimerRef.current) {
    clearTimeout(debounceTimerRef.current);
  }

  // Skip empty input
  if (!text.trim()) {
    setSuggestions([]);
    setShowSuggestions(false);
    return;
  }

  setLoadingSuggestions(true);

  // Debounce for 500ms
  debounceTimerRef.current = setTimeout(async () => {
    const results = await fetchSuggestions(text);
    setSuggestions(results);
    setShowSuggestions(results.length > 0);
  }, 500);
}, []);
```

#### `handleSuggestionSelect(suggestion: string)`

Handles suggestion selection:

```typescript
const handleSuggestionSelect = useCallback((suggestion: string) => {
  setInput(suggestion);
  setShowSuggestions(false);
  setSuggestions([]);
  setSelectedSuggestionIndex(-1);
  inputRef.current?.focus();
}, []);
```

### Effects

#### Auto-close on empty input

```typescript
useEffect(() => {
  if (!input.trim()) {
    setShowSuggestions(false);
    setSuggestions([]);
    setSelectedSuggestionIndex(-1);
  }
}, [input]);
```

#### Click outside to close

```typescript
useEffect(() => {
  const handleClickOutside = (event: MouseEvent) => {
    if (
      dropdownRef.current &&
      !dropdownRef.current.contains(event.target as Node) &&
      inputRef.current &&
      !inputRef.current.contains(event.target as Node)
    ) {
      setShowSuggestions(false);
    }
  };

  if (showSuggestions) {
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }
}, [showSuggestions]);
```

#### Cleanup on unmount

```typescript
useEffect(() => {
  return () => {
    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
    }
  };
}, []);
```

## Testing

### Manual Testing Checklist

- [ ] Type text and verify suggestions appear after 500ms
- [ ] Verify rapid typing cancels previous API calls
- [ ] Test keyboard navigation (arrow keys)
- [ ] Test Enter key to select suggestion
- [ ] Test Escape key to close dropdown
- [ ] Test clicking on suggestion
- [ ] Test click outside to close
- [ ] Verify dropdown closes when input is cleared
- [ ] Verify dropdown closes when message is sent
- [ ] Test with empty API response
- [ ] Test with API error (should fail silently)
- [ ] Test with missing environment variables

### Test Scenarios

#### Scenario 1: Basic Flow
1. Start typing "weekend"
2. Wait 500ms
3. Verify suggestions appear
4. Click a suggestion
5. Verify input is populated
6. Verify dropdown closes

#### Scenario 2: Keyboard Navigation
1. Type "train"
2. Wait for suggestions
3. Press Down Arrow twice
4. Verify second suggestion is highlighted
5. Press Enter
6. Verify suggestion is selected

#### Scenario 3: Message Send
1. Type "london"
2. Wait for suggestions
3. Press Enter without selecting
4. Verify message is sent (not suggestion selected)
5. Verify dropdown closes after send

## Troubleshooting

### Suggestions Not Appearing

1. **Check environment variables**
   ```bash
   cat frontend/.env.local
   ```
   Verify `NEXT_PUBLIC_SUGGESTIONS_API_URL` and `NEXT_PUBLIC_SUGGESTIONS_API_KEY` are set.

2. **Check API is running**
   ```bash
   curl -X POST http://localhost:8080/suggestions \
     -H "Content-Type: application/json" \
     -H "X-API-Key: your-key" \
     -d '{"typed_text": "test", "user_metadata": {"language": "en", "location": "London"}}'
   ```

3. **Check browser console**
   - Look for "Suggestions API not configured" warning
   - Look for API error logs with status codes
   - Check Network tab for failed requests

### 422 Unprocessable Entity Error

This indicates the API rejected the request format. Check console logs for:
```
Suggestions API error: 422 {
  status: 422,
  body: "...", // API's error message
  requestBody: {...} // What we sent
}
```

Common causes:
- Text is too short (API may require minimum length)
- Invalid characters in input
- Incorrect user_metadata format
- API validation rule changes

### Dropdown Positioning Issues

If dropdown appears in wrong location:
1. Verify parent container has `position: relative` (line 859 in ChatWindow.tsx)
2. Check z-index conflicts with other UI elements
3. Verify `bottom-full mb-1` classes for above-input positioning

### Debounce Not Working

If API is called too frequently:
1. Check `setTimeout` duration (should be 500ms)
2. Verify `clearTimeout` is called on new input
3. Check for multiple event handlers on input

## Performance Considerations

### API Call Optimization

- **Debouncing**: Reduces API calls by 80-90% during typing
- **Empty input check**: Skips API call entirely for empty strings
- **Validation**: Client-side checks before making request

### Memory Management

- **Timer cleanup**: `clearTimeout` on component unmount
- **Event listener cleanup**: Proper cleanup in useEffect return
- **State reset**: Clear suggestions when not needed

### Network Efficiency

- **Request size**: ~100 bytes (minimal payload)
- **Response caching**: Not implemented (could be added)
- **Request cancellation**: Could use AbortController for in-flight requests

## Future Enhancements

### Potential Improvements

1. **Dynamic User Metadata**
   - Detect browser language from `navigator.language`
   - Allow user to set location in profile
   - Use geolocation API for location

2. **Caching**
   - Cache suggestions for same queries
   - TTL-based cache invalidation
   - Local storage for offline support

3. **Analytics**
   - Track suggestion usage rate
   - Monitor API response times
   - A/B test debounce duration

4. **Enhanced UX**
   - Show suggestion categories
   - Highlight matching text in suggestions
   - Add icons for suggestion types
   - Show recently used suggestions

5. **Accessibility**
   - Add ARIA attributes for screen readers
   - Announce suggestion count to screen readers
   - Add role="combobox" to input
   - Implement aria-activedescendant

6. **Smart Suggestions**
   - Context-aware suggestions based on conversation history
   - Personalized suggestions based on user's past queries
   - Multi-language support

7. **Performance**
   - Request cancellation for stale requests
   - Suggestion prefetching
   - Progressive loading for large result sets

## API Integration Guide

### For Backend Developers

If you need to modify the suggestions API:

1. **Endpoint must remain**: `POST /suggestions`
2. **Request format**:
   ```typescript
   {
     typed_text: string;     // User's current input
     user_metadata: {
       language: string;     // ISO language code
       location: string;     // City or country name
     }
   }
   ```
3. **Response format**:
   ```typescript
   {
     suggestions: string[];  // Array of suggestion strings
   }
   ```
4. **Status codes**:
   - `200`: Success with suggestions
   - `422`: Validation error (include error details in response body)
   - `5xx`: Server error (frontend will fail silently)

### For Frontend Developers

To modify the integration:

1. **API function**: `frontend/lib/api.ts:295-344`
2. **UI component**: `frontend/components/chat/ChatWindow.tsx:859-940`
3. **State management**: Lines 101-113 in ChatWindow.tsx
4. **Event handlers**: Lines 477-513 in ChatWindow.tsx

## Security Considerations

### API Key Storage

- API key is stored in `.env.local` (not committed to git)
- Exposed to browser via `NEXT_PUBLIC_` prefix
- **Note**: For production, consider server-side proxy to hide API key

### Input Validation

- No SQL injection risk (REST API)
- No XSS risk (React escapes rendered text)
- API validates input server-side

### Rate Limiting

- Debouncing provides client-side rate limiting
- Consider adding request queue for heavy usage
- Server should implement rate limiting per API key

## Support

For issues or questions:
1. Check this documentation
2. Review console logs for detailed error messages
3. Test API directly with curl
4. Check environment configuration
5. Verify suggestions API is running

---

**Last Updated**: 2025-12-16
**Version**: 1.0
**Maintainer**: Development Team
