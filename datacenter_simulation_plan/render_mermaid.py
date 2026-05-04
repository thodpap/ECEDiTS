import os
import re
import subprocess
import tempfile
import json

def render_mermaid_local(mermaid_code, output_path):
    """Renders Mermaid code to an image locally using mermaid-cli (mmdc)."""
    # Create a temporary file for the mermaid code
    with tempfile.NamedTemporaryFile(suffix=".mmd", delete=False, mode='w', encoding='utf-8') as temp_mmd:
        temp_mmd.write(mermaid_code)
        temp_mmd_path = temp_mmd.name

    # Create a temporary puppeteer config file to disable sandbox
    puppeteer_config = {
        "args": ["--no-sandbox", "--disable-setuid-sandbox"]
    }
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode='w', encoding='utf-8') as temp_config:
        json.dump(puppeteer_config, temp_config)
        temp_config_path = temp_config.name

    try:
        # Use npx to run mermaid-cli locally
        command = [
            "npx", "-y", "@mermaid-js/mermaid-cli",
            "-i", temp_mmd_path,
            "-o", output_path,
            "-b", "white",
            "--puppeteerConfigFile", temp_config_path
        ]
        
        print(f"Running local render command for: {output_path}")
        result = subprocess.run(command, capture_output=True, text=True)
        
        if result.returncode != 0:
            print(f"Error rendering mermaid locally: {result.stderr}")
            return False
        return True
    except Exception as e:
        print(f"Exception during local rendering: {e}")
        return False
    finally:
        # Clean up temporary files
        if os.path.exists(temp_mmd_path):
            os.remove(temp_mmd_path)
        if os.path.exists(temp_config_path):
            os.remove(temp_config_path)

def main():
    # Paths relative to the script location
    script_dir = os.path.dirname(os.path.abspath(__file__))
    readme_path = os.path.join(script_dir, "README.md")
    images_dir = os.path.join(script_dir, "images")
    
    if not os.path.exists(images_dir):
        os.makedirs(images_dir)
        print(f"Created directory: {images_dir}")

    if not os.path.exists(readme_path):
        print(f"Error: {readme_path} not found.")
        return

    with open(readme_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Find mermaid blocks
    pattern_raw = r"```mermaid\s*\n(.*?)\n```"
    pattern_processed = r"<!-- MERMAID_SOURCE_START\n(.*?)\nMERMAID_SOURCE_END -->"
    
    mermaid_blocks_raw = re.findall(pattern_raw, content, re.DOTALL)
    mermaid_blocks_processed = re.findall(pattern_processed, content, re.DOTALL)
    
    if not mermaid_blocks_raw and not mermaid_blocks_processed:
        print("No mermaid blocks found in README.md")
        return

    new_content = content
    
    # Process raw blocks
    for i, block in enumerate(mermaid_blocks_raw):
        image_name = f"architecture_diagram.png" if i == 0 else f"diagram_{i}.png"
        image_rel_path = os.path.join("images", image_name)
        image_full_path = os.path.join(images_dir, image_name)
        
        print(f"Rendering raw block {i+1} locally...")
        success = render_mermaid_local(block, image_full_path)
        
        if success:
            old_block = f"```mermaid\n{block}\n```"
            new_entry = f"<!-- MERMAID_SOURCE_START\n{block}\nMERMAID_SOURCE_END -->\n![Architecture Diagram]({image_rel_path})"
            new_content = new_content.replace(old_block, new_entry, 1)

    # Process already processed blocks (updates)
    for i, block in enumerate(mermaid_blocks_processed):
        image_name = f"architecture_diagram.png" if i == 0 else f"diagram_{i}.png"
        image_full_path = os.path.join(images_dir, image_name)
        
        print(f"Updating processed block {i+1} locally...")
        render_mermaid_local(block, image_full_path)

    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(new_content)
    
    print("README.md updated with local diagram images.")

if __name__ == "__main__":
    main()
