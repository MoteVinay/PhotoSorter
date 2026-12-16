# import cv2
# import numpy as np
# from typing import List

# def get_images(paths : List[str] | str) -> List[np.ndarray]:
#     images: List[np.ndarray] = []
#     if type(paths) == 'str':
#         img = cv2.imread(str(img_path))
#         images.append(img)
#     else:
        
#         for img_path in paths:
#             img = cv2.imread(str(img_path))
#             if img is not None:
#                 images.append(img)

#     return images

import base64
from pathlib import Path
from typing import List
import cv2
import numpy as np


def get_images_base64(paths: List[str] | str) -> List[str]:
    path_list = [paths] if isinstance(paths, str) else paths
    encoded_images: List[str] = []

    for img_path in path_list:
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        ok, buf = cv2.imencode(".jpg", img)
        if ok:
            encoded_images.append(base64.b64encode(buf.tobytes()).decode("ascii"))

    return encoded_images