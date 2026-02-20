---
name: transcript-processor
description: This skill should be used when the user asks to "整理转录文字", "处理视频转录", "整理录音文字", "转录文本格式化", "把转录转成 Obsidian 格式", or uploads transcription files (text, SRT, JSON) that need to be cleaned and formatted into Obsidian Markdown documents.
version: 0.1.0
---

# Transcript Processor Skill

Process and format transcription text from videos, audio recordings, and other sources into clean, structured Obsidian Markdown documents.

## When to Use

This skill is triggered when:
- User asks to process transcription text: "整理转录文字", "处理视频转录", "整理录音文字", "转录文本格式化", "把转录转成 Obsidian 格式"
- User uploads transcription files (text, SRT, JSON formats)
- User needs to clean and structure raw transcription content

## Core Workflow

### Step 1: Receive Input

Accept input from user:
- Uploaded files (text, SRT, JSON)
- Pasted text content
- File paths to existing transcription files

### Step 2: Format Detection

Automatically detect input format using pattern matching:
- **Plain text**: No timestamp patterns detected
- **Timestamped text**: Patterns like `00:01:23` or `[00:01:23]`
- **SRT format**: Standard subtitle format with sequence numbers
- **JSON format**: Structured data with timestamps, speakers, etc.

See `references/input-formats.md` for detailed detection methods and regex patterns.

### Step 3: User Configuration

Before processing, use AskQuestion tool to collect user preferences. **First question**: Content type selection.

**0. Content type selection** (NEW - first question):
   - 课程/教程 (Course/Tutorial)
   - 会议记录 (Meeting)
   - 访谈/对话 (Interview/Dialogue)
   - 讲座/演讲 (Lecture/Speech)
   - 播客/音频节目 (Podcast/Audio)
   - 自定义 (Custom - manual configuration)

If user selects a template type:
- Automatically apply template's default configuration
- User can still adjust specific options
- Display template's default settings for confirmation

See `references/templates.md` for detailed template configurations.

Then collect remaining preferences:

1. **Timestamp handling**:
   - Keep as section markers: `## Title [00:01:23]`
   - Keep inline: `[00:01:23] Text content`
   - Remove timestamps
   - Show only at paragraph start

2. **Text cleaning level**:
   - Light cleaning (remove obvious filler words like "嗯", "啊")
   - Medium cleaning (remove filler words and duplicates)
   - Heavy cleaning (remove filler words, duplicates, and auto-correct errors)
   - No cleaning (format only, preserve original text)

3. **Structuring options**:
   - **Segmentation**: Auto (topic detection), by time (every X minutes), by length (every X characters), or no segmentation
   - **Title generation**: Auto-generate titles, numbered sections, or no titles

4. **Frontmatter fields**:
   - Basic (title, date, tags)
   - Complete (title, date, tags, source, duration, speaker, type)
   - Custom (user-specified fields)

5. **Tag handling** (IMPORTANT: Maximum 3 tags):
   - Auto-suggest tags (based on content analysis, **maximum 3 tags**)
   - Manual input (**remind user: maximum 3 tags**)
   - No tags

   **Tag selection strategy** (when auto-suggesting):
   - 1st tag: Content type (课程/会议/访谈/讲座/播客)
   - 2nd tag: Topic (based on content analysis)
   - 3rd tag: Scene (直播/录播/线上/线下, or other scene-related)

6. **Output location and naming**:
   - Output directory (ask user or default to `转录整理/` folder in source directory)
   - File naming (based on source filename, custom name, or date-title format)

See `references/user-config-guide.md` for detailed explanations of each option.

### Step 4: Text Cleaning

Apply cleaning based on user configuration:
- Remove filler words (see `references/cleaning-rules.md` for complete list)
- Remove duplicate content
- Auto-correct transcription errors using context
- Preserve core meaning and content

### Step 5: Structuring

Structure the content based on user preferences:
- Segment text into logical paragraphs
- Generate section titles
- Handle timestamps according to user choice
- Create hierarchical structure

See `references/structuring-guide.md` for detailed methods.

### Step 6: Generate Frontmatter

Extract metadata and generate YAML frontmatter:
- Title (from content or user input)
- Date (current date in YYYY-MM-DD format)
- Tags (auto-suggested or user-provided, **maximum 3 tags**)
- Additional fields based on user configuration

**Tag limit enforcement**:
- If auto-suggesting: Select maximum 3 most important tags (content type > topic > scene)
- If user manually inputs: Remind user of 3-tag limit, truncate if more than 3 provided
- Priority: Content type tag (1st) > Topic tag (2nd) > Scene tag (3rd)

Follow Obsidian conventions: no manual `createTime` or `updateTime` fields (handled by plugins).

### Step 7: Confirm Output

Ask user to confirm:
- Output directory path
- File name
- Preview key configuration choices

### Step 8: Generate Document

Create Obsidian Markdown file with:
- Proper frontmatter (with maximum 3 tags)
- Structured content with headings
- Timestamps (if configured)
- Clean, readable format

**Special handling for Meeting template**:
- If content type is "会议记录", generate two files:
  1. **Transcript version**: Cleaned and structured transcript with timestamps
  2. **Meeting summary version**: Structured meeting summary following standard format
     - Extract basic info (time, location, attendees, host, recorder)
     - Extract conclusions (marked with ✅)
     - Extract decisions (table format: decision item, content, decision maker, effective time)
     - Extract action items (table format: action item, Owner, deadline, acceptance criteria, dependencies)
     - Extract deliverables/outcomes (marked with ✅ and 🔄)
     - Extract key information summary (organized by topic)
     - Extract risks and blockers (table format: risk/blocker, impact, current signal, response action, Owner)
- See `references/meeting-summary-guide.md` for detailed meeting summary generation rules

See `references/obsidian-format.md` for format specifications.

## Integration with Existing Systems

- **Use obsidian-markdown skill**: Ensure output follows Obsidian syntax
- **Follow conventions.mdc**: File naming, frontmatter standards
- **Reference lifeos-review skill**: User confirmation patterns and workflow structure

## Progressive Disclosure

This skill uses progressive disclosure:
- **SKILL.md** (this file): Core workflow and essential information
- **references/**: Detailed guides loaded only when needed
  - `input-formats.md`: Format detection details
  - `cleaning-rules.md`: Text cleaning rules and filler word lists
  - `structuring-guide.md`: Segmentation and title generation methods
  - `obsidian-format.md`: Obsidian format specifications
  - `user-config-guide.md`: Configuration options explained
  - `templates.md`: Template configurations for different content types
  - `meeting-summary-guide.md`: Meeting summary generation rules (for meeting template)

## Key Principles

1. **User configuration first**: Always ask for user preferences before processing
2. **Preserve meaning**: Cleaning should not change core content meaning
3. **Error marking**: Mark uncertain content with `[不确定]` or similar markers
4. **Format compatibility**: Support multiple input formats with auto-detection
5. **Default values**: Provide sensible defaults for all configuration options

## Example Workflow

1. User uploads transcription file or pastes text
2. Skill detects format (e.g., timestamped text)
3. **Skill asks user: "What type of content is this? [课程/教程, 会议记录, 访谈/对话, 讲座/演讲, 播客/音频节目, 自定义]"**
4. If template selected: Skill applies template defaults and shows configuration
5. Skill asks user: "How should I handle timestamps? [4 options]" (or uses template default)
6. Skill asks user: "What cleaning level? [4 options]" (or uses template default)
7. Skill asks user: "How should I structure this? [segmentation + title options]" (or uses template default)
8. Skill asks user: "Tags? [Auto-suggest max 3, Manual max 3, or No tags]"
9. Skill processes text according to user choices
10. **If meeting template**: Generate both transcript version and meeting summary version
11. Skill asks: "Where should I save this? [default: 转录整理/ folder]"
12. Skill generates clean Obsidian Markdown document(s) with maximum 3 tags

## References

- **input-formats.md**: Format detection methods and patterns
- **cleaning-rules.md**: Text cleaning rules and filler word lists
- **structuring-guide.md**: Segmentation and title generation strategies
- **obsidian-format.md**: Obsidian format specifications and conventions (includes 3-tag limit)
- **user-config-guide.md**: Complete configuration options guide (includes template selection)
- **templates.md**: Template configurations for 5 content types
- **meeting-summary-guide.md**: Meeting summary generation rules and format

Load reference files only when needed - don't load all at once.
