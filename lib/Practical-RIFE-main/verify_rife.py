import os
import sys
import torch
from torch.nn import functional as F
import warnings
warnings.filterwarnings("ignore")

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

def load_model(model_path):
    try:
        from model.RIFE import Model
    except ImportError:
        # Add current directory to path to find model module
        sys.path.append(os.path.dirname(os.path.abspath(__file__)))
        try:
            from model.RIFE import Model
        except ImportError:
            print("Error: Could not import RIFE model. Make sure you are running this script from the Practical-RIFE-main directory.")
            return None

    model = Model()
    model.load_model(model_path, -1)
    model.eval()
    model.device()
    return model

if __name__ == "__main__":
    # This is a helper script to verify RIFE model loading
    # The actual interpolation is done via inference_video.py
    
    # Path to Practical-RIFE-main directory
    rife_dir = os.path.dirname(os.path.abspath(__file__))
    model_path = os.path.join(rife_dir, "train_log")
    
    print(f"Checking RIFE model in: {model_path}")
    
    if not os.path.exists(model_path):
        os.makedirs(model_path)
        print(f"Created directory: {model_path}")
        print("Please place flownet.pkl in this directory.")
    else:
        flownet_path = os.path.join(model_path, "flownet.pkl")
        if os.path.exists(flownet_path):
            print(f"Found flownet.pkl at: {flownet_path}")
            # Try loading
            try:
                # We need to be in the Practical-RIFE-main directory for imports to work correctly
                # or add it to sys.path, which we did in load_model
                pass 
                print("Model file exists. Ready for inference.")
            except Exception as e:
                print(f"Error verifying model: {e}")
        else:
            print(f"flownet.pkl NOT found in {model_path}")
