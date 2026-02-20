# Imagen Skill - Setup & API Reference

## Setup

### 1. Get a GrsAI API Key

1. 在 GrsAI 控制台创建/复制 API Key
2. 保存到本地环境变量（不要写进仓库）

### 2. Set Environment Variable

**Windows (PowerShell):**
```powershell
$env:GRS_API_KEY = "your-api-key-here"

# To persist across sessions, add to your PowerShell profile:
Add-Content $PROFILE "`n`$env:GRS_API_KEY = 'your-api-key-here'"
```

**Windows (CMD):**
```cmd
set GRS_API_KEY=your-api-key-here

# To persist, use System Properties > Environment Variables
```

**macOS/Linux:**
```bash
export GRS_API_KEY="your-api-key-here"

# Add to ~/.zshrc or ~/.bashrc to persist
echo 'export GRS_API_KEY="your-api-key-here"' >> ~/.zshrc
```

## API Reference

### Base URLs

- **国内直连**: `https://grsai.dakka.com.cn`
- **海外**: `https://grsaiapi.com`

### Endpoints (POST)

- **GPT Image**: `/v1/draw/completions`
- **Nano Banana**: `/v1/draw/nano-banana`
- **Get Result**: `/v1/draw/result` (with `{ "id": "xxxxx" }`)

## Script Parameters

### Python Script (Cross-Platform)

```bash
python scripts/generate_image.py <prompt> [output_path] [--size SIZE]
```

| Parameter | Required | Default | Description |
|-----------|----------|---------|-------------|
| `prompt` | Yes | - | Text description of desired image |
| `output_path` | No | `./generated-image.png` | Where to save the image |
| `--size` | No | 模型默认值 | Size / aspect ratio depends on model |

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GRS_API_KEY` | Yes | - | Your GrsAI API key |
| `GRS_BASE_URL` | No | `https://grsai.dakka.com.cn` | API base URL |
| `IMAGE_SIZE` | No | (model default) | Default size/aspect ratio |

## Usage Examples

### Basic Generation

```bash
python scripts/generate_image.py "A serene mountain landscape at dawn"
```

### Custom Output Path

```bash
python scripts/generate_image.py "Minimalist logo design" "./assets/logo.png"
```

### High Resolution

```bash
python scripts/generate_image.py --size 2K "Detailed portrait" "./high-res.png"
```

## Prompt Tips

### For Best Results

1. **Be specific**: "A red sports car" vs "A cherry red 1967 Mustang convertible"
2. **Include style**: "in watercolor style", "photorealistic", "minimalist flat design"
3. **Mention lighting**: "golden hour lighting", "soft diffused light", "dramatic shadows"
4. **Specify composition**: "close-up", "wide angle", "from above", "centered"

### Advanced Prompting (Photorealistic / Professional)

- **Lens**: "85mm f/1.4 lens", "50mm prime"
- **Lighting**: "three-point lighting", "soft key light from left", "catchlights in eyes"
- **Film/era**: "Kodak Portra 400 color palette", "1990s disposable camera quality"
- **Face preservation**: "Keep the facial features exactly consistent"
- **Texture**: "natural skin texture with visible pores", "fine wool texture visible"

## Troubleshooting

### "GRS_API_KEY not set"
Ensure the environment variable is set in your current shell. See Setup above for OS-specific commands.

### HTTP 400
- Check prompt for special characters that may break JSON
- Ensure prompt isn't empty; verify API key is valid

### HTTP 429
- Rate limited — wait and retry; consider upgrading API quota

### No image data in response
- Model may have refused the prompt (content policy); try rephrasing

### Image corrupted / won't open
- Ensure Python 3.6+; check network; verify output path is writable

### Windows
- Ensure Python is in PATH; use forward slashes or escaped backslashes in paths

## API Costs & Limitations

请在 GrsAI 控制台查看当前计费与用量。Maximum prompt length and content restrictions vary by model; rate limits apply by API tier.
