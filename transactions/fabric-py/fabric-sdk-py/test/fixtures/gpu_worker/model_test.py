def get_model_bundle():
    import sys, os

    # Compute the absolute path to the ECEDiTS project root
    # ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../"))
    # print("📂 Adding to sys.path:", ROOT_DIR)

    # Add to sys.path
    # if ROOT_DIR not in sys.path:
    #     sys.path.append(ROOT_DIR)

    import torch
    import numpy as np
    import pandas as pd
    from power_mlp import PowerMLP

    # ---------------------------------------------------------------
    # 1. Load the saved inference bundle
    # ---------------------------------------------------------------
    base_dir = os.path.dirname(os.path.realpath(__file__))
    bundle_path = os.path.join(base_dir, "mlp_power_predictor.pth")
    bundle = torch.load(bundle_path, map_location="cpu")
    # print(f"✅ Loaded model bundle: {bundle_path}")

    # ---------------------------------------------------------------
    # 2. Recreate the model architecture
    # ---------------------------------------------------------------
    # Extract parameters from bundle; infer from state_dict if missing
    hidden = bundle.get("hidden", None)
    dropout = bundle.get("dropout", 0.3)
    use_batchnorm = bundle.get("use_batchnorm", None)
    
    state_dict = bundle["model_state_dict"]
    
    # Infer hidden size from state_dict if not in bundle
    if hidden is None:
        # net.0.weight shape is [hidden, in_feats]
        hidden = state_dict["net.0.weight"].shape[0]
        print(f"⚠️  Inferred hidden={hidden} from state_dict")
    
    # Infer use_batchnorm from state_dict if not in bundle
    if use_batchnorm is None:
        # Check if BatchNorm layers exist in state_dict
        use_batchnorm = "net.1.running_mean" in state_dict
        print(f"⚠️  Inferred use_batchnorm={use_batchnorm} from state_dict")
    
    print(f"🔧 Creating PowerMLP with: in_feats={len(bundle['feature_cols'])}, hidden={hidden}, dropout={dropout}, use_batchnorm={use_batchnorm}")
    
    model = PowerMLP(
        in_feats=len(bundle["feature_cols"]),
        hidden=hidden,
        dropout=dropout,
        use_batchnorm=use_batchnorm
    )
    model.load_state_dict(bundle["model_state_dict"])
    model.eval()
    # print("✅ Model loaded and ready for inference!")

    return model, bundle

    # ---------------------------------------------------------------
    # 3. Create a dummy input
    # ---------------------------------------------------------------
    # NOTE: In real use, you'd preprocess exactly like training (scaling + OHE)
    # Here we just simulate numeric input of correct dimension.

    dummy_features = np.random.rand(len(bundle["feature_cols"])).astype(np.float32)
    x = torch.tensor(dummy_features).unsqueeze(0)  # shape: (1, n_features)

    # ---------------------------------------------------------------
    # 4. Run prediction
    # ---------------------------------------------------------------
    with torch.no_grad():
        pred_scaled = model(x).item()

    # Undo target scaling to get Watts
    pred_power = pred_scaled * bundle["target_scale"] + bundle["target_mean"]

    print(f"⚡ Predicted power: {pred_power:.2f} W")
    return pred_power
