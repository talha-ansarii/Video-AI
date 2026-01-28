import subprocess
import os
from langchain.tools import tool

def _run_ffmpeg(cmd: list):
    """Helper function to run ffmpeg command."""
    try:
        subprocess.run(cmd, check=True, capture_output=True)
    except subprocess.CalledProcessError as e:
        print(f"FFmpeg Error: {e.stderr.decode()}")
        raise e

@tool
def adjust_volume(input_file: str, volume_factor: float) -> str:
    """Adjusts audio volume of a video."""
    os.makedirs("temp", exist_ok=True)
    output_file = "temp/volume_adjusted.mp4"

    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_file,
        "-filter:a", f"volume={volume_factor}",
        output_file
    ]

    _run_ffmpeg(cmd)
    return output_file

@tool
def trim_video(input_file: str, start_time: str, end_time: str = None, duration: str = None) -> str:
    """Trims video from a start time to an end time or for a specific duration.
    Format for time: HH:MM:SS or seconds.
    """
    os.makedirs("temp", exist_ok=True)
    output_file = "temp/trimmed.mp4"

    cmd = ["ffmpeg", "-y", "-ss", start_time, "-i", input_file]
    
    if duration:
        cmd.extend(["-t", duration])
    elif end_time:
        cmd.extend(["-to", end_time])
        
    cmd.extend(["-c", "copy", output_file])

    _run_ffmpeg(cmd)
    return output_file

@tool
def crop_video(input_file: str, width: int, height: int, x: int, y: int) -> str:
    """Crops the video to a specific area (w:h:x:y)."""
    os.makedirs("temp", exist_ok=True)
    output_file = "temp/cropped.mp4"

    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_file,
        "-vf", f"crop={width}:{height}:{x}:{y}",
        output_file
    ]

    _run_ffmpeg(cmd)
    return output_file

@tool
def extract_audio(input_file: str, output_format: str = "mp3") -> str:
    """Extracts audio from a video file."""
    os.makedirs("temp", exist_ok=True)
    output_file = f"temp/audio.{output_format}"

    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_file,
        "-vn",
        output_file
    ]

    _run_ffmpeg(cmd)
    return output_file

@tool
def resize_video(input_file: str, width: int, height: int) -> str:
    """Resizes video resolution."""
    os.makedirs("temp", exist_ok=True)
    output_file = "temp/resized.mp4"

    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_file,
        "-vf", f"scale={width}:{height}",
        output_file
    ]

    _run_ffmpeg(cmd)
    return output_file

@tool
def speed_up_video(input_file: str, speed_factor: float) -> str:
    """Changes playback speed (video and audio). 
    speed_factor > 1 speeds up, < 1 slows down.
    """
    os.makedirs("temp", exist_ok=True)
    output_file = "temp/speed_changed.mp4"
    
    # Calculate setpts (video) and atempo (audio)
    # setpts should be 1/speed_factor
    # atempo should be speed_factor
    # Note: atempo is limited to 0.5 to 2.0. For larger changes, multiple atempo filters are needed, 
    # but for simplicity we'll assume reasonable range or let ffmpeg handle/error.
    
    video_pts = 1 / speed_factor
    
    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_file,
        "-filter_complex", f"[0:v]setpts={video_pts}*PTS[v];[0:a]atempo={speed_factor}[a]",
        "-map", "[v]",
        "-map", "[a]",
        output_file
    ]

    _run_ffmpeg(cmd)
    return output_file

@tool
def convert_format(input_file: str, output_format: str) -> str:
    """Converts video to a different container format (e.g., mp4 to avi)."""
    os.makedirs("temp", exist_ok=True)
    output_file = f"temp/converted.{output_format}"

    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_file,
        output_file
    ]

    _run_ffmpeg(cmd)
    return output_file


@tool
def remove_silence(input_file: str, silence_threshold: str = "-30dB", min_silence_len: float = 0.3) -> str:
    """Removes silent sections from the video.
    silence_threshold: Threshold in dB (e.g., -30dB).
    min_silence_len: Minimum duration of silence to detect (in seconds).
    """
    os.makedirs("temp", exist_ok=True)
    output_file = "temp/silence_removed.mp4"

    # 1. Detect silence
    detect_cmd = [
        "ffmpeg", "-i", input_file,
        "-af", f"silencedetect=noise={silence_threshold}:d={min_silence_len}",
        "-f", "null", "-"
    ]
    try:
        result = subprocess.run(detect_cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        print(f"Error detecting silence: {e.stderr}")
        raise e

    # 2. Parse silence output
    silence_starts = []
    silence_ends = []
    for line in result.stderr.splitlines():
        if "silence_start" in line:
            silence_starts.append(float(line.split("silence_start: ")[1]))
        if "silence_end" in line:
             # Extract extraction of silence_end, line format: [silencedetect @ 0x...] silence_end: 12.345 | silence_duration: ...
            parts = line.split("silence_end: ")
            if len(parts) > 1:
                end_time = parts[1].split("|")[0].strip()
                silence_ends.append(float(end_time))

    # If no silence found, return original (or copy)
    if not silence_starts:
        print("No silence detected.")
        return input_file

    # 3. Create segments to KEEP
    # We keep everything NOT in a silence gap.
    # Gap 1: [start[0], end[0]], Gap 2: [start[1], end[1]]...
    # Keep: [0, start[0]], [end[0], start[1]], [end[1], start[2]] ... [end[N], total_duration]
    
    # Get total duration
    probe_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", input_file]
    total_duration = float(subprocess.check_output(probe_cmd).decode().strip())

    segments = []
    current_time = 0.0
    
    # Ensure lists are aligned (handle edge case where silence starts at end and has no end tag yet or similar)
    count = min(len(silence_starts), len(silence_ends))
    
    for i in range(count):
        start = silence_starts[i]
        end = silence_ends[i]
        
        # Keep segment from current_time to start of silence
        if start > current_time:
            segments.append((current_time, start))
        
        current_time = end
        
    # Append last segment
    if current_time < total_duration:
        segments.append((current_time, total_duration))

    # 4. Construct Filter Complex
    # [0:v]trim=start=0:end=10,setpts=PTS-STARTPTS[v0];
    # [0:a]atrim=start=0:end=10,asetpts=PTS-STARTPTS[a0]; ...
    # [v0][a0][v1][a1]...concat=n=N:v=1:a=1[outv][outa]
    
    filter_complex = ""
    for i, (start, end) in enumerate(segments):
        # Video trim
        filter_complex += f"[0:v]trim=start={start}:end={end},setpts=PTS-STARTPTS[v{i}];"
        # Audio trim
        filter_complex += f"[0:a]atrim=start={start}:end={end},asetpts=PTS-STARTPTS[a{i}];"
    
    concat_map = ""
    for i in range(len(segments)):
        concat_map += f"[v{i}][a{i}]"
    
    filter_complex += f"{concat_map}concat=n={len(segments)}:v=1:a=1[outv][outa]"

    cmd = [
        "ffmpeg", "-y",
        "-i", input_file,
        "-filter_complex", filter_complex,
        "-map", "[outv]", "-map", "[outa]",
        output_file
    ]

    _run_ffmpeg(cmd)
    return output_file

@tool
def auto_reframe(input_file: str) -> str:
    """Smartly crops video to 9:16 vertical format using face detection."""
    try:
        import cv2
    except ImportError:
        return "Error: opencv-python is not installed."
        
    os.makedirs("temp", exist_ok=True)
    output_file = "temp/reframed.mp4"

    cap = cv2.VideoCapture(input_file)
    if not cap.isOpened():
        return "Error: Could not open video."

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    # Target 9:16 aspect ratio
    target_width = int(height * 9 / 16)
    if target_width > width:
        # If video is too narrow, just take center crop or max width
        target_width = width
        # Adjust height? No, usually we want full height for vertical.

    # Detect faces in a few frames to find average X center
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    
    centers = []
    frame_count = 0
    stride = 30 # Check every 30th frame
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        if frame_count % stride == 0:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.1, 4)
            for (x, y, w, h) in faces:
                centers.append(x + w // 2)
                # Just take the first face found for simplicity
                break 
        frame_count += 1
    
    cap.release()

    if centers:
        avg_center_x = sum(centers) // len(centers)
    else:
        avg_center_x = width // 2 # Fallback to center

    # Calculate crop coordinates
    crop_x = int(avg_center_x - target_width // 2)
    # Clamp x
    if crop_x < 0: crop_x = 0
    if crop_x + target_width > width: crop_x = width - target_width
    
    crop_cmd = [
        "ffmpeg", "-y",
        "-i", input_file,
        "-vf", f"crop={target_width}:{height}:{crop_x}:0",
        output_file
    ]
    
    _run_ffmpeg(crop_cmd)
    return output_file

@tool
def add_captions(input_file: str) -> str:
    """Generates transcripts using Gemini and burns captions into the video."""
    os.makedirs("temp", exist_ok=True)
    output_file = "temp/captioned.mp4"
    srt_file = "temp/captions.srt"

    # Use Gemini directly inside the tool
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_core.messages import HumanMessage
    import base64

    try:
        llm = ChatGoogleGenerativeAI(model="gemini-2.5-pro", temperature=0)
    except Exception as e:
        return f"Error: Could not initialize Gemini API. Please ensure GOOGLE_API_KEY is set. Details: {e}"

    # Read audio/video file and encode
    # For Gemini, we can pass video bytes directly if small enough, but usually better to extract audio first to save bandwidth/tokens
    # Let's extract audio first for the model prompt
    audio_path = "temp/temp_audio.mp3"
    subprocess.run(["ffmpeg", "-y", "-i", input_file, "-vn", "-ab", "64k", audio_path], check=True, capture_output=True)
    
    with open(audio_path, "rb") as f:
        audio_data = base64.b64encode(f.read()).decode("utf-8")

    prompt = """
    Listen to this audio and generate an SRT (SubRip Subtitle) formatted transcript.
    Strictly follow the SRT format:
    1
    00:00:01,000 --> 00:00:04,000
    Subtitle text here.

    Do not include any other text, markdown, or explanation. return ONLY the SRT content.
    """

    msg = HumanMessage(
        content=[
            {"type": "text", "text": prompt},
            {
                "type": "media",
                "mime_type": "audio/mp3",
                "data": audio_data,
            },
        ]
    )

    response = llm.invoke([msg])
    srt_content = response.content.strip()
    
    # Clean up markdown code blocks if present
    if srt_content.startswith("```"):
        srt_content = srt_content.strip("`").replace("srt\n", "").replace("markdown\n", "")

    with open(srt_file, "w") as f:
        f.write(srt_content)

    # Burn subtitles
    # FFmpeg subtitles filter needs absolute path and proper escaping
    srt_abs_path = os.path.abspath(srt_file)
    # Escape colon for ffmpeg filter graph syntax (e.g. C:/path -> C\:/path on windows, but good practice generally if complex)
    # Actually on unix just absolute path is usually fine, but let's be careful with string formatting
    
    # Burn subtitles using the subtitles filter (requires libass)
    # Now that ffmpeg-full is installed, we can hardburn captions
    srt_abs_path = os.path.abspath(srt_file)
    # Escape special characters for filter syntax
    srt_escaped = srt_abs_path.replace('\\', '\\\\').replace(':', '\\:')
    
    cmd = [
        "ffmpeg", "-y",
        "-i", input_file,
        "-vf", f"subtitles={srt_escaped}",
        output_file
    ]

    _run_ffmpeg(cmd)
    return output_file

@tool
def generate_thumbnail(input_file: str) -> str:
    """Generates a custom AI thumbnail based on the video transcript.
    Uses Gemini to understand content and Imagen 3 to generate the image.
    """
    try:
        from google import genai
        from google.genai import types
        import mimetypes
    except ImportError:
        return "Error: google-genai is not installed. Please run `uv add google-genai`."

    os.makedirs("temp", exist_ok=True)
    output_image = "temp/ai_thumbnail.png"
    
    # 1. Extract Audio and Get Transcript (Reuse/Duplicate logic from add_captions for now to keep tool self-contained or refactor later)
    # Ideally should refactor transcript generation into a helper, but for now inlining for safety
    audio_path = "temp/temp_thumbnail_audio.mp3"
    try:
        subprocess.run(["ffmpeg", "-y", "-i", input_file, "-vn", "-ab", "64k", audio_path], check=True, capture_output=True)
    except subprocess.CalledProcessError:
        return "Error extracting audio for thumbnail generation."

    # Use Gemini via LangChain for transcript summary (easier for text)
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_core.messages import HumanMessage
    import base64
    
    try:
         llm_chat = ChatGoogleGenerativeAI(model="gemini-2.0-flash", temperature=0.7)
    except Exception as e:
        return f"Error initializing Gemini: {e}"

    with open(audio_path, "rb") as f:
        audio_data = base64.b64encode(f.read()).decode("utf-8")

    # Step 1: Get Visual Description from Audio
    prompt_desc = """
    Listen to this audio which is the content of a video.
    Generate a detailed visual description for a CLICKBAIT, VIRAL YouTube thumbnail for this video.
    Describe the subject, facial expression, background, and lighting. 
    Make it exciting and high quality. 
    Strictly output ONLY the visual description prompt, nothing else.
    """
    
    msg = HumanMessage(content=[
        {"type": "text", "text": prompt_desc},
        {"type": "media", "mime_type": "audio/mp3", "data": audio_data},
    ])
    
    response_desc = llm_chat.invoke([msg])
    visual_prompt = response_desc.content.strip()
    print(f"Generated Thumbnail Prompt: {visual_prompt}")

    # Step 2: Generate Image using Google GenAI SDK (Imagen 3)
    api_key = os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        return "Error: GOOGLE_API_KEY not found."

    client = genai.Client(api_key=api_key)
    
    # User requested specific model "gemini-3-pro-image-preview".
    # Falls back to gemini-2.0-flash if that specific model name fails, but let's try strict adherence first or use the robust one.
    model_name = "gemini-3-pro-image-preview" # User explicitly requested this model. 

    contents = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=visual_prompt),
            ],
        ),
    ]
    
    generate_content_config = types.GenerateContentConfig(
        response_modalities=["IMAGE"],
        image_config=types.ImageConfig(
            image_size="1024x1024", 
        ),
    )

    try:
        print(f"Generating image with prompt: {visual_prompt[:50]}...")
        
        # Try non-streaming first to catch errors better
        response = client.models.generate_content(
            model=model_name,
            contents=contents,
            config=generate_content_config,
        )
        
        # print(f"Response: {response}") # Debug print
        
        if response.candidates and response.candidates[0].content and response.candidates[0].content.parts:
            for part in response.candidates[0].content.parts:
                if part.inline_data and part.inline_data.data:
                     # Found image data
                    # SDK returns raw bytes in inline_data.data matching the response modality
                    image_data = part.inline_data.data
                    
                    # Guess extension based on mime type
                    mime_type = part.inline_data.mime_type
                    ext = mimetypes.guess_extension(mime_type) if mime_type else ".png"
                    if not ext: ext = ".png" # Fallback
                    
                    # Update output filename with correct extension
                    final_output_image = f"temp/ai_thumbnail{ext}"
                    
                    with open(final_output_image, "wb") as f:
                        f.write(image_data)
                    print(f"Image saved to {final_output_image}")
                    return final_output_image

        
        print("No image part found in response.")
        return "Error: No image generated."

    except Exception as e:
        print(f"Exception during generation: {e}")
        return f"Error generating image: {e}"
