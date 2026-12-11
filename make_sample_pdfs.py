"""Create two small FICTIONAL papers so you can try the app immediately.

    python scripts/make_sample_pdfs.py
"""
from pathlib import Path

import pymupdf

NOTICE = "SYNTHETIC SAMPLE FOR TESTING - NOT REAL RESEARCH"

PAPERS = {
    "sample_paper_leaf_cnn.pdf": {
        "title": "Lightweight CNNs for Leaf Disease Detection",
        "authors": "Asha Example, Ravi Sample",
        "pages": [
            [
                ("Abstract", "We study a lightweight convolutional neural network for detecting "
                 "leaf diseases on low-cost phones. The model is trained on photographs of tomato "
                 "leaves and is designed to run without an internet connection."),
                ("1. Introduction", "Farmers often lack quick access to plant pathologists. Phone "
                 "based screening could help them act earlier. Large models are difficult to run "
                 "on inexpensive devices, which motivates a compact design."),
                ("2. Methodology", "We use a MobileNet style backbone with depthwise separable "
                 "convolutions and transfer learning. Images are resized to 224 by 224 pixels and "
                 "augmented with random flips and brightness changes."),
            ],
            [
                ("3. Dataset", "The dataset contains 4200 tomato leaf photographs in five disease "
                 "classes, all collected indoors under controlled lighting."),
                ("4. Results", "The proposed model reached an accuracy of 91.4 percent and a macro "
                 "F1 score of 0.89 on the held out test set. The model file is 9 megabytes."),
                ("5. Limitations", "All images were captured indoors under controlled lighting, so "
                 "performance in real fields is unknown. The study covers only tomato leaves and "
                 "was not validated on other crops. We did not measure battery consumption."),
                ("6. Conclusion", "A compact network can screen leaf images on a phone. Future "
                 "work should collect field images and evaluate additional crops."),
            ],
        ],
    },
    "sample_paper_crop_transformer.pdf": {
        "title": "Vision Transformers for Crop Disease Recognition",
        "authors": "Meena Placeholder, John Demo",
        "pages": [
            [
                ("Abstract", "We evaluate a small vision transformer for recognising crop diseases "
                 "from images of rice and wheat plants."),
                ("1. Introduction", "Automatic disease recognition may reduce crop losses. "
                 "Transformers can model long range relationships in an image but usually need "
                 "large amounts of training data."),
                ("2. Methodology", "We fine tune a small vision transformer that was pretrained on "
                 "natural images. Training uses the AdamW optimiser and early stopping."),
            ],
            [
                ("3. Dataset", "We use 6000 images of rice and wheat from a single research farm."),
                ("4. Results", "The transformer achieved an accuracy of 93.1 percent. Inference "
                 "took 420 milliseconds per image on a mid range phone."),
                ("5. Limitations", "The images come from a single research farm, so the model may "
                 "not generalise to other regions. Inference is slow on inexpensive phones. The "
                 "evaluation was not validated in real field conditions with farmers."),
                ("6. Conclusion", "Transformers are accurate but costly. Future work should study "
                 "model compression and data from several regions."),
            ],
        ],
    },
}


def build(path: Path, paper: dict) -> None:
    document = pymupdf.open()
    for number, sections in enumerate(paper["pages"]):
        page = document.new_page()  # A4-like page
        y = 60
        page.insert_text((60, 30), NOTICE, fontsize=8)
        if number == 0:
            page.insert_text((60, y), paper["title"], fontsize=17)
            page.insert_text((60, y + 24), paper["authors"], fontsize=11)
            y += 55
        for heading, body in sections:
            page.insert_text((60, y), heading, fontsize=13)
            box = pymupdf.Rect(60, y + 8, 535, y + 110)
            page.insert_textbox(box, body, fontsize=11)
            y += 120
    document.set_metadata({"title": paper["title"], "author": paper["authors"]})
    document.save(path)
    document.close()


if __name__ == "__main__":
    folder = Path(__file__).resolve().parents[2] / "research" / "experiments" / "samples"
    folder.mkdir(parents=True, exist_ok=True)
    for filename, paper in PAPERS.items():
        build(folder / filename, paper)
        print(f"Created {folder / filename}")
