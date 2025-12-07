import subprocess
import sys
import os


def main():
    chainlit_app_path = os.path.join("src", "ui", "chainlit_app.py")
    
    if not os.path.exists(chainlit_app_path):
        print(f"Error: Chainlit app not found at {chainlit_app_path}")
        sys.exit(1)
    
    print("=" * 60)
    print("Starting Erica Chatbot UI with Chainlit")
    print("=" * 60)
    print(f"\nLaunching: {chainlit_app_path}")
    print("\nThe chatbot will open in your browser automatically.")
    print("Press Ctrl+C to stop the server.\n")
    print("=" * 60)
    
    try:
        subprocess.run(
            ["chainlit", "run", chainlit_app_path, "-w"],
            check=True
        )
    except KeyboardInterrupt:
        print("\n\nShutting down Erica Chatbot UI...")
        sys.exit(0)
    except subprocess.CalledProcessError as e:
        print(f"\nError running Chainlit: {e}")
        sys.exit(1)
    except FileNotFoundError:
        print("\nError: 'chainlit' command not found.")
        print("Please install Chainlit with: pip install chainlit>=1.0.0")
        sys.exit(1)


if __name__ == "__main__":
    main()
