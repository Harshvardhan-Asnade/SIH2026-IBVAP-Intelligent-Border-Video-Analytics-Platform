"""Face Embedding and Cosine Matching Module (Phase 10).

Generates 128-dimensional normalized facial structural embeddings using 2D DCT
frequency decomposition with illumination-invariance.
"""

import logging
from typing import List, Union
import cv2
import numpy as np

logger = logging.getLogger(__name__)


class FaceEmbedder:
    """Extracts 128-dimensional L2-normalized facial embeddings."""

    EMBEDDING_DIM = 128
    TARGET_SIZE = (64, 64)

    def extract_embedding(self, face_img: np.ndarray) -> List[float]:
        """Generate 128-dimensional normalized facial embedding vector."""
        if face_img is None or face_img.size == 0:
            return [0.0] * self.EMBEDDING_DIM

        # 1. Convert to grayscale
        gray = cv2.cvtColor(face_img, cv2.COLOR_BGR2GRAY) if len(face_img.shape) == 3 else face_img.copy()

        # 2. Resize to standard canonical resolution
        resized = cv2.resize(gray, self.TARGET_SIZE, interpolation=cv2.INTER_AREA)

        # 3. Apply CLAHE to eliminate shadows and localized lighting differences
        clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
        normalized_img = clahe.apply(resized).astype(np.float32) / 255.0

        # 4. Compute 2D Discrete Cosine Transform
        dct_matrix = cv2.dct(normalized_img)

        # 5. Zero out DC component (mean brightness across the image)
        dct_matrix[0, 0] = 0.0

        # 6. Extract the top 16x8 = 128 low-frequency structural coefficients
        low_freq = dct_matrix[0:16, 0:8].flatten()
        low_freq[0] = 0.0

        # 7. L2 Normalization
        norm = np.linalg.norm(low_freq)
        if norm > 1e-6:
            low_freq /= norm
        else:
            low_freq = np.zeros(self.EMBEDDING_DIM, dtype=np.float32)

        return [round(float(v), 6) for v in low_freq]

    @staticmethod
    def compute_similarity(emb1: Union[List[float], np.ndarray], emb2: Union[List[float], np.ndarray]) -> float:
        """Compute cosine similarity score between two normalized 128-dimensional embeddings."""
        v1 = np.array(emb1, dtype=np.float32)
        v2 = np.array(emb2, dtype=np.float32)

        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)

        if norm1 < 1e-6 or norm2 < 1e-6:
            return 0.0

        dot = float(np.dot(v1, v2) / (norm1 * norm2))
        # Clamp to [0.0, 1.0]
        return round(max(0.0, min(1.0, dot)), 4)
