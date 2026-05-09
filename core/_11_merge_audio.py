import os
import subprocess
import ast

import pandas as pd
from pydub import AudioSegment
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.console import Console
from core.utils import *
from core.utils.models import *
console = Console()

DUB_VOCAL_FILE = 'output/dub.mp3'

DUB_SUB_FILE = 'output/dub.srt'
DUB_SUB_BILINGUAL_FILE = 'output/dub_bilingual.srt'
OUTPUT_FILE_TEMPLATE = f"{_AUDIO_SEGS_DIR}/{{}}.wav"


def _eval_excel_cell(val):
    if isinstance(val, str):
        return ast.literal_eval(val)
    return val


def load_and_flatten_data(excel_file):
    """Load and flatten Excel data"""
    df = pd.read_excel(excel_file)
    lines = [_eval_excel_cell(line) for line in df['lines'].tolist()]
    lines = [item for sublist in lines for item in sublist]
    
    new_sub_times = [_eval_excel_cell(time) for time in df['new_sub_times'].tolist()]
    new_sub_times = [item for sublist in new_sub_times for item in sublist]

    src_lines = []
    if 'src_lines' in df.columns:
        src_lines_raw = [_eval_excel_cell(line) for line in df['src_lines'].tolist()]
        for item in src_lines_raw:
            if isinstance(item, list):
                src_lines.extend(item)
            elif isinstance(item, str) and item.strip():
                src_lines.append(item.strip())

    return df, lines, new_sub_times, src_lines

def get_audio_files(df):
    """Generate a list of audio file paths"""
    audios = []
    for index, row in df.iterrows():
        number = row['number']
        line_count = len(_eval_excel_cell(row['lines']))
        for line_index in range(line_count):
            temp_file = OUTPUT_FILE_TEMPLATE.format(f"{number}_{line_index}")
            audios.append(temp_file)
    return audios

def process_audio_segment(audio_file):
    """Process a single audio segment with MP3 compression"""
    temp_file = f"{audio_file}_temp.mp3"
    ffmpeg_cmd = [
        get_ffmpeg_executable(), '-y',
        '-i', audio_file,
        '-ar', '16000',
        '-ac', '1',
        '-b:a', '64k',
        temp_file
    ]
    subprocess.run(ffmpeg_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    audio_segment = AudioSegment.from_mp3(temp_file)
    os.remove(temp_file)
    return audio_segment

def merge_audio_segments(audios, new_sub_times, sample_rate, task_context=None):
    merged_audio = AudioSegment.silent(duration=0, frame_rate=sample_rate)
    
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), BarColumn(), TaskProgressColumn()) as progress:
        merge_task = progress.add_task("🎵 Merging audio segments...", total=len(audios))
        
        for i, (audio_file, time_range) in enumerate(zip(audios, new_sub_times)):
            if task_context is not None:
                task_context.wait_if_paused()
            if not os.path.exists(audio_file):
                console.print(f"[bold yellow]⚠️  Warning: File {audio_file} does not exist, skipping...[/bold yellow]")
                progress.advance(merge_task)
                continue
                
            audio_segment = process_audio_segment(audio_file)
            start_time, end_time = time_range
            
            # Add silence segment
            if i > 0:
                prev_end = new_sub_times[i-1][1]
                silence_duration = start_time - prev_end
                if silence_duration > 0:
                    silence = AudioSegment.silent(duration=int(silence_duration * 1000), frame_rate=sample_rate)
                    merged_audio += silence
            elif start_time > 0:
                silence = AudioSegment.silent(duration=int(start_time * 1000), frame_rate=sample_rate)
                merged_audio += silence
                
            merged_audio += audio_segment
            progress.advance(merge_task)
    
    return merged_audio

def _format_srt_time(ts):
    return (
        f"{int(ts//3600):02d}:{int((ts%3600)//60):02d}:"
        f"{int(ts%60):02d},{int((ts*1000)%1000):03d}"
    )


def create_srt_subtitle():
    df, lines, new_sub_times, src_lines = load_and_flatten_data(_8_1_AUDIO_TASK)
    has_aligned_src = len(src_lines) == len(lines)

    with open(DUB_SUB_FILE, 'w', encoding='utf-8') as f_cn, open(
        DUB_SUB_BILINGUAL_FILE, 'w', encoding='utf-8'
    ) as f_bi:
        for i, ((start_time, end_time), line) in enumerate(zip(new_sub_times, lines), 1):
            start_str = _format_srt_time(start_time)
            end_str = _format_srt_time(end_time)

            # Chinese-only subtitle
            f_cn.write(f"{i}\n")
            f_cn.write(f"{start_str} --> {end_str}\n")
            f_cn.write(f"{line}\n\n")

            # Bilingual subtitle (Chinese + source)
            f_bi.write(f"{i}\n")
            f_bi.write(f"{start_str} --> {end_str}\n")
            if has_aligned_src:
                f_bi.write(f"{line}\n{src_lines[i-1]}\n\n")
            else:
                f_bi.write(f"{line}\n\n")

    rprint(f"[bold green]✅ Subtitle file created: {DUB_SUB_FILE}[/bold green]")
    rprint(f"[bold green]✅ Subtitle file created: {DUB_SUB_BILINGUAL_FILE}[/bold green]")

def merge_full_audio(task_context=None):
    """Main function: Process the complete audio merging process"""
    console.print("\n[bold cyan]🎬 Starting audio merging process...[/bold cyan]")
    
    with console.status("[bold cyan]📊 Loading data from Excel...[/bold cyan]"):
        df, lines, new_sub_times, _ = load_and_flatten_data(_8_1_AUDIO_TASK)
    console.print("[bold green]✅ Data loaded successfully[/bold green]")
    
    with console.status("[bold cyan]🔍 Getting audio file list...[/bold cyan]"):
        audios = get_audio_files(df)
    console.print(f"[bold green]✅ Found {len(audios)} audio segments[/bold green]")
    
    with console.status("[bold cyan]📝 Generating subtitle file...[/bold cyan]"):
        create_srt_subtitle()
    
    if not os.path.exists(audios[0]):
        console.print(f"[bold red]❌ Error: First audio file {audios[0]} does not exist![/bold red]")
        return
    
    sample_rate = 16000
    console.print(f"[bold green]✅ Sample rate: {sample_rate}Hz[/bold green]")

    console.print("[bold cyan]🔄 Starting audio merge process...[/bold cyan]")
    merged_audio = merge_audio_segments(
        audios,
        new_sub_times,
        sample_rate,
        task_context=task_context,
    )
    
    with console.status("[bold cyan]💾 Exporting final audio file...[/bold cyan]"):
        merged_audio = merged_audio.set_frame_rate(16000).set_channels(1)
        merged_audio.export(DUB_VOCAL_FILE, format="mp3", parameters=["-b:a", "64k"])
    console.print(f"[bold green]✅ Audio file successfully merged![/bold green]")
    console.print(f"[bold green]📁 Output file: {DUB_VOCAL_FILE}[/bold green]")

if __name__ == "__main__":
    merge_full_audio()
