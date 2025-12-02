"""
Content processors for different media types
Handles PDF extraction, video transcription, etc.
"""
import asyncio
import re
from typing import Dict, Any, Optional, List, Tuple
from pathlib import Path
from dataclasses import dataclass

import aiohttp
from aiohttp import ClientTimeout


@dataclass
class VideoTranscript:
    """Container for video transcript with timestamps"""
    video_id: str
    url: str
    title: str
    transcript: str
    segments: List[Dict[str, Any]]  # List of {text, start, end}
    duration: Optional[float]
    metadata: Dict[str, Any]


@dataclass
class PDFContent:
    """Container for PDF content"""
    url: str
    title: str
    text: str
    num_pages: int
    metadata: Dict[str, Any]


class YouTubeProcessor:
    """
    YouTube video processor
    Downloads audio and transcribes using distil-whisper
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize YouTube processor
        
        Args:
            config: Configuration dict
        """
        self.config = config
        self.download_dir = Path(config.get('download_dir', './data/raw'))
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = ClientTimeout(total=config.get('request_timeout', 60))
        self._whisper_model = None
    
    @staticmethod
    def extract_video_id(url: str) -> Optional[str]:
        """
        Extract YouTube video ID from URL
        
        Args:
            url: YouTube URL
            
        Returns:
            Video ID or None
        """
        patterns = [
            r'(?:youtube\.com/watch\?v=|youtu\.be/)([^&\n?#]+)',
            r'youtube\.com/embed/([^&\n?#]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        
        return None
    
    async def download_audio(self, url: str) -> Optional[Path]:
        """
        Download YouTube video audio using yt-dlp
        
        Args:
            url: YouTube video URL
            
        Returns:
            Path to downloaded audio file or None
        """
        try:
            import yt_dlp
            
            video_id = self.extract_video_id(url)
            if not video_id:
                print(f"Could not extract video ID from: {url}")
                return None
            
            audio_path = self.download_dir / f"{video_id}.mp3"
            
            # Skip if already downloaded
            if audio_path.exists():
                print(f"Audio already downloaded: {audio_path}")
                return audio_path
            
            # Download options
            ydl_opts = {
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'outtmpl': str(self.download_dir / f'{video_id}.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
            }
            
            # Download audio
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                title = info.get('title', f'Video {video_id}')
                duration = info.get('duration', None)
                
                print(f"Downloaded audio for: {title}")
                
                return audio_path, title, duration
        
        except ImportError:
            print("yt-dlp not installed. Install with: pip install yt-dlp")
            return None
        except Exception as e:
            print(f"Error downloading audio from {url}: {e}")
            return None
    
    def get_whisper_model(self):
        """
        Load distil-whisper model (lazy loading)
        
        Returns:
            Whisper model
        """
        if self._whisper_model is None:
            try:
                from transformers import pipeline
                
                print("Loading distil-whisper model...")
                self._whisper_model = pipeline(
                    "automatic-speech-recognition",
                    model="distil-whisper/distil-large-v2",
                    device=-1  # Use CPU, set to 0 for GPU
                )
                print("Distil-whisper model loaded")
            
            except ImportError:
                print("transformers not installed. Install with: pip install transformers")
                raise
        
        return self._whisper_model
    
    def transcribe_audio(self, audio_path: Path, return_timestamps: bool = True) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Transcribe audio file using distil-whisper
        
        Args:
            audio_path: Path to audio file
            return_timestamps: Whether to return word-level timestamps
            
        Returns:
            Tuple of (full_transcript, segments_list)
        """
        try:
            model = self.get_whisper_model()
            
            print(f"Transcribing audio: {audio_path}")
            
            # Transcribe with timestamps
            result = model(
                str(audio_path),
                return_timestamps=return_timestamps,
                chunk_length_s=30,
                batch_size=16
            )
            
            # Extract full transcript
            full_transcript = result['text']
            
            # Extract segments with timestamps
            segments = []
            if 'chunks' in result:
                for chunk in result['chunks']:
                    segments.append({
                        'text': chunk['text'],
                        'start': chunk['timestamp'][0] if chunk['timestamp'][0] is not None else 0.0,
                        'end': chunk['timestamp'][1] if chunk['timestamp'][1] is not None else 0.0
                    })
            
            print(f"Transcription complete. Length: {len(full_transcript)} chars, {len(segments)} segments")
            
            return full_transcript, segments
        
        except Exception as e:
            print(f"Error transcribing audio {audio_path}: {e}")
            return "", []
    
    async def process_video(self, url: str) -> Optional[VideoTranscript]:
        """
        Download and transcribe YouTube video
        
        Args:
            url: YouTube video URL
            
        Returns:
            VideoTranscript object or None
        """
        video_id = self.extract_video_id(url)
        if not video_id:
            print(f"Could not extract video ID from: {url}")
            return None
        
        try:
            # Download audio
            result = await self.download_audio(url)
            if result is None:
                return None
            
            audio_path, title, duration = result
            
            # Transcribe audio (run in thread pool to avoid blocking)
            loop = asyncio.get_event_loop()
            transcript, segments = await loop.run_in_executor(
                None, 
                self.transcribe_audio, 
                audio_path, 
                True
            )
            
            if not transcript:
                print(f"No transcript generated for: {url}")
                return None
            
            return VideoTranscript(
                video_id=video_id,
                url=url,
                title=title,
                transcript=transcript,
                segments=segments,
                duration=duration,
                metadata={
                    'platform': 'youtube',
                    'video_id': video_id,
                    'audio_path': str(audio_path),
                    'num_segments': len(segments)
                }
            )
        
        except Exception as e:
            print(f"Error processing video {url}: {e}")
            return None


class PDFProcessor:
    """
    PDF content processor
    Extracts text and metadata from PDF files
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize PDF processor
        
        Args:
            config: Configuration dict
        """
        self.config = config
        self.download_dir = Path(config.get('download_dir', './data/raw'))
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = ClientTimeout(total=config.get('request_timeout', 60))
    
    async def download_pdf(self, url: str) -> Optional[Path]:
        """
        Download PDF file
        
        Args:
            url: PDF URL
            
        Returns:
            Path to downloaded file or None
        """
        try:
            # Generate filename from URL
            filename = url.split('/')[-1]
            if not filename.endswith('.pdf'):
                filename += '.pdf'
            
            filepath = self.download_dir / filename
            
            # Skip if already downloaded
            if filepath.exists():
                print(f"PDF already downloaded: {filepath}")
                return filepath
            
            # Download file
            async with aiohttp.ClientSession(timeout=self.timeout) as session:
                async with session.get(url) as response:
                    if response.status == 200:
                        content = await response.read()
                        filepath.write_bytes(content)
                        print(f"Downloaded PDF: {url} -> {filepath}")
                        return filepath
                    else:
                        print(f"Failed to download PDF (status {response.status}): {url}")
                        return None
        
        except Exception as e:
            print(f"Error downloading PDF {url}: {e}")
            return None
    
    def extract_text(self, pdf_path: Path) -> Optional[PDFContent]:
        """
        Extract text from PDF file
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            PDFContent object or None
        """
        try:
            # Try using PyPDF2
            try:
                import PyPDF2
                
                with open(pdf_path, 'rb') as file:
                    reader = PyPDF2.PdfReader(file)
                    num_pages = len(reader.pages)
                    
                    text_parts = []
                    for page_num, page in enumerate(reader.pages, 1):
                        text = page.extract_text()
                        if text:
                            text_parts.append(f"[Page {page_num}]\n{text}")
                    
                    full_text = '\n\n'.join(text_parts)
                    
                    metadata = {
                        'num_pages': num_pages,
                        'extractor': 'PyPDF2'
                    }
                    
                    # Try to get PDF metadata
                    if reader.metadata:
                        metadata['title'] = reader.metadata.get('/Title', '')
                        metadata['author'] = reader.metadata.get('/Author', '')
                        metadata['subject'] = reader.metadata.get('/Subject', '')
                    
                    title = metadata.get('title', pdf_path.stem)
                    
                    return PDFContent(
                        url=str(pdf_path),
                        title=title,
                        text=full_text,
                        num_pages=num_pages,
                        metadata=metadata
                    )
            
            except ImportError:
                print("PyPDF2 not installed, trying pdfplumber")
                
                # Try using pdfplumber
                try:
                    import pdfplumber
                    
                    text_parts = []
                    with pdfplumber.open(pdf_path) as pdf:
                        num_pages = len(pdf.pages)
                        
                        for page_num, page in enumerate(pdf.pages, 1):
                            text = page.extract_text()
                            if text:
                                text_parts.append(f"[Page {page_num}]\n{text}")
                        
                        full_text = '\n\n'.join(text_parts)
                        
                        metadata = {
                            'num_pages': num_pages,
                            'extractor': 'pdfplumber'
                        }
                        
                        return PDFContent(
                            url=str(pdf_path),
                            title=pdf_path.stem,
                            text=full_text,
                            num_pages=num_pages,
                            metadata=metadata
                        )
                
                except ImportError:
                    print("Neither PyPDF2 nor pdfplumber is installed")
                    return None
        
        except Exception as e:
            print(f"Error extracting text from PDF {pdf_path}: {e}")
            return None
    
    async def process_pdf(self, url: str) -> Optional[PDFContent]:
        """
        Process PDF as reference only (no download/parsing)
        
        Args:
            url: PDF URL
            
        Returns:
            PDFContent object with reference info only
        """
        try:
            # Extract filename from URL for title
            filename = url.split('/')[-1]
            title = filename.replace('.pdf', '').replace('_', ' ').replace('-', ' ').title()
            
            # Return minimal PDFContent object with just the reference
            return PDFContent(
                url=url,
                title=title,
                text=f"PDF Reference: {url}",  # Just store the reference
                num_pages=0,  # Unknown since we're not parsing
                metadata={
                    'is_reference': True,
                    'filename': filename
                }
            )
        
        except Exception as e:
            print(f"Error creating PDF reference for {url}: {e}")
            return None


class ContentProcessorFactory:
    """
    Factory for creating content processors
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize factory
        
        Args:
            config: Configuration dict
        """
        self.config = config
        self.youtube_processor = YouTubeProcessor(config)
        self.pdf_processor = PDFProcessor(config)
    
    def get_content_type(self, url: str) -> str:
        """
        Determine content type from URL
        
        Args:
            url: URL to analyze
            
        Returns:
            Content type: 'video', 'pdf', or 'web'
        """
        url_lower = url.lower()
        
        if 'youtube.com' in url_lower or 'youtu.be' in url_lower:
            return 'video'
        elif url_lower.endswith('.pdf'):
            return 'pdf'
        else:
            return 'web'
    
    async def process_url(self, url: str, content_type: Optional[str] = None) -> Optional[Any]:
        """
        Process URL based on content type
        
        Args:
            url: URL to process
            content_type: Optional content type override
            
        Returns:
            Processed content or None
        """
        if content_type is None:
            content_type = self.get_content_type(url)
        
        try:
            if content_type == 'video':
                return await self.youtube_processor.process_video(url)
            elif content_type == 'pdf':
                return await self.pdf_processor.process_pdf(url)
            else:
                # Web pages handled by WebScraper
                return None
        
        except Exception as e:
            print(f"Error processing {content_type} URL {url}: {e}")
            return None
