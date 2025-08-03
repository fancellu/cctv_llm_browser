#!/usr/bin/env python3
"""
HTML viewer generator for security footage analysis
Creates an interactive HTML interface for reviewing videos with people detected
"""

from pathlib import Path
import json

def generate_camera_index(camera_dir, day_dirs):
    """Generate camera index HTML linking to day directories"""
    index_items = []
    total_videos = 0
    
    for day_dir, video_count in day_dirs.items():
        day_name = day_dir.name
        total_videos += video_count
        index_items.append(
            f'        <li><a href="{day_name}/videos_with_people.html">{day_name} ({video_count} videos)</a></li>'
        )
    
    camera_name = camera_dir.name
    html_content = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{camera_name} - Security Footage</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }}
        .container {{ max-width: 800px; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; }}
        ul {{ list-style-type: none; padding: 0; }}
        li {{ margin: 10px 0; padding: 15px; background: #f8f9fa; border-radius: 4px; }}
        a {{ text-decoration: none; color: #007bff; font-weight: bold; }}
        a:hover {{ color: #0056b3; }}
        .stats {{ background: #e3f2fd; padding: 15px; border-radius: 4px; margin-bottom: 20px; }}
        .back {{ margin-bottom: 20px; }}
        .back a {{ color: #6c757d; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="back"><a href="../index.html">← Back to All Cameras</a></div>
        <h1>{camera_name} - Security Footage</h1>
        <div class="stats">
            <strong>Total days with people: {len(day_dirs)}</strong><br>
            <strong>Total videos with people: {total_videos}</strong>
        </div>
        <h2>Days</h2>
        <ul>
{chr(10).join(index_items)}
        </ul>
    </div>
</body>
</html>'''
    
    index_path = camera_dir / "index.html"
    with open(index_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    return index_path

def generate_root_index(root_dir, cameras_data):
    """Generate root index HTML linking to camera directories"""
    index_items = []
    total_videos = 0
    total_days = 0
    
    for camera_dir, day_count, video_count in cameras_data:
        camera_name = camera_dir.name
        total_videos += video_count
        total_days += day_count
        index_items.append(
            f'        <li><a href="{camera_name}/index.html">{camera_name} ({day_count} days, {video_count} videos)</a></li>'
        )
    
    html_content = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Security Footage - All Cameras</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }}
        .container {{ max-width: 800px; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; }}
        ul {{ list-style-type: none; padding: 0; }}
        li {{ margin: 10px 0; padding: 15px; background: #f8f9fa; border-radius: 4px; }}
        a {{ text-decoration: none; color: #007bff; font-weight: bold; }}
        a:hover {{ color: #0056b3; }}
        .stats {{ background: #e3f2fd; padding: 15px; border-radius: 4px; margin-bottom: 20px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Security Footage - All Cameras</h1>
        <div class="stats">
            <strong>Total cameras: {len(cameras_data)}</strong><br>
            <strong>Total days with people: {total_days}</strong><br>
            <strong>Total videos with people: {total_videos}</strong>
        </div>
        <h2>Cameras</h2>
        <ul>
{chr(10).join(index_items)}
        </ul>
    </div>
</body>
</html>'''
    
    index_path = Path(root_dir) / "index.html"
    with open(index_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    return index_path

def generate_html_viewer(person_videos, output_dir):
    """Generate HTML viewer for videos with people"""
    # Generate list items and read descriptions
    video_items = []
    video_data = {}
    
    for video_path in person_videos:
        video_name = video_path.name
        txt_path = video_path.with_suffix('.txt')
        
        # Read description content
        try:
            with open(txt_path, 'r', encoding='utf-8') as f:
                description = f.read()
        except:
            description = "Error: Could not read description file"
        
        # Store data for JavaScript (escape properly)
        video_data[video_name] = description
        
        video_items.append(
            f'                <li class="video-item" onclick="loadVideo(\'{video_name}\')">' +
            f'\n                    {video_name}\n' +
            f'                </li>'
        )
    
    video_list_html = '\n'.join(video_items)
    total_count = len(person_videos)
    video_data_json = json.dumps(video_data)
    
    # Build complete HTML
    html_content = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Security Footage - Videos with People</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; height: 100vh; overflow: hidden; }}
        .container {{ display: flex; gap: 20px; max-width: 1400px; height: calc(100vh - 80px); }}
        .sidebar {{ width: 300px; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); display: flex; flex-direction: column; }}
        .main {{ flex: 1; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); overflow-y: auto; }}
        .video-list {{ list-style: none; padding: 0; margin: 0; overflow-y: auto; flex: 1; }}
        .video-item {{ padding: 10px; margin: 5px 0; background: #f8f9fa; border-radius: 4px; cursor: pointer; transition: background 0.2s; }}
        .video-item:hover {{ background: #e9ecef; }}
        .video-item.active {{ background: #007bff; color: white; }}
        .video-player {{ width: 100%; max-width: 800px; margin-bottom: 20px; }}
        .description {{ background: #f8f9fa; padding: 15px; border-radius: 4px; white-space: pre-wrap; font-family: monospace; }}
        .no-selection {{ text-align: center; color: #666; padding: 50px; }}
        h1 {{ color: #333; margin-bottom: 20px; }}
        h2 {{ color: #555; margin-bottom: 15px; }}
        .stats {{ background: #e3f2fd; padding: 10px; border-radius: 4px; margin-bottom: 20px; font-size: 14px; }}
    </style>
</head>
<body>
    <div class="back" style="margin-bottom: 20px;"><a href="../index.html" style="color: #6c757d; text-decoration: none;">← Back to Camera Days</a></div>
    <h1>Security Footage - Videos with People Detected</h1>
    
    <div class="container">
        <div class="sidebar">
            <div class="stats">
                <strong>Total videos with people: {total_count}</strong>
            </div>
            <h2>Video Files</h2>
            <ul class="video-list" id="videoList">
{video_list_html}
            </ul>
        </div>
        
        <div class="main">
            <div id="content">
                <div class="no-selection">
                    <h2>Select a video from the list</h2>
                    <p>Click on any video filename to view it and see the AI analysis.</p>
                </div>
            </div>
        </div>
    </div>

    <script>
        // Embedded video descriptions
        const videoDescriptions = {video_data_json};
        
        function loadVideo(filename) {{
            document.querySelectorAll('.video-item').forEach(item => item.classList.remove('active'));
            event.target.classList.add('active');
            
            const content = document.getElementById('content');
            const description = videoDescriptions[filename] || 'No description available';
            
            content.innerHTML = `
                <h2>${{filename}}</h2>
                <video class="video-player" controls>
                    <source src="${{filename}}" type="video/mp4">
                    Your browser does not support the video tag.
                </video>
                <h3>AI Analysis</h3>
                <div class="description">${{description}}</div>
            `;
        }}
    </script>
</body>
</html>'''
    
    # Save HTML file
    html_path = Path(output_dir) / "videos_with_people.html"
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    return html_path