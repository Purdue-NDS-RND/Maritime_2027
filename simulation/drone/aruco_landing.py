"""Estimate a target origin from calibrated ArUco corners."""

from dataclasses import dataclass
import time

import cv2
from cv2 import aruco
import numpy as np


def marker_detector(*, refine=False):
    dictionary = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
    detector = getattr(aruco, "ArucoDetector", None)
    parameters = aruco.DetectorParameters() if detector else aruco.DetectorParameters_create()
    if refine:
        parameters.cornerRefinementMethod = aruco.CORNER_REFINE_SUBPIX
    if detector:
        return detector(dictionary, parameters).detectMarkers
    return lambda gray: aruco.detectMarkers(gray, dictionary, parameters=parameters)


@dataclass(frozen=True)
class LandingTarget:
    tag_id: int
    camera_relative_frd_m: tuple[float, float, float]


class LandingVision:
    def __init__(self, *, camera_matrix, distortion, image_size, frd_from_optical,
                 tag_corners, max_age_s, clock=time.monotonic):
        self.camera_matrix = camera_matrix
        self.distortion = distortion
        self.image_size = image_size
        self.frd_from_optical = frd_from_optical
        # The four canonical corners for each ID share the desired target origin.
        self.tag_corners = tag_corners
        self.detect = marker_detector(refine=True)
        self.max_age_s = max_age_s
        self.clock = clock
        self.last_stamp = None
        self.last_valid_at = None

    def last_valid_age_s(self):
        if self.last_valid_at is not None:
            return self.clock() - self.last_valid_at
        return None

    def observe(self, gray, expected, *, stamp, received_at):
        if self.last_stamp is not None and stamp <= self.last_stamp:
            return None
        self.last_stamp = stamp
        if not expected or not 0 <= self.clock() - received_at <= self.max_age_s:
            return None
        if gray.shape != self.image_size[::-1] or gray.dtype != np.uint8:
            raise ValueError("Camera image does not match the calibrated grayscale image size")
        corners, ids, _ = self.detect(gray)
        if ids is None:
            return None
        for tag_id in expected:
            matches = np.flatnonzero(ids.ravel() == tag_id)
            if len(matches) != 1:
                continue
            pixels = corners[matches[0]].reshape(4, 2).astype(np.float64)
            points = self.tag_corners[tag_id]
            solved, rotation, translation = cv2.solvePnP(
                points, pixels, self.camera_matrix, self.distortion,
            )
            if not solved:
                continue
            projected, _ = cv2.projectPoints(
                points, rotation, translation, self.camera_matrix, self.distortion,
            )
            errors = np.linalg.norm(projected.reshape(4, 2) - pixels, axis=1)
            optical_m = translation.ravel()
            if errors.max() <= 2.5 and 0.04 < optical_m[2] < 12 and np.linalg.norm(optical_m) < 15:
                if self.clock() - received_at > self.max_age_s:
                    return None
                self.last_valid_at = received_at
                # Rotate axes only. ArduPilot applies the camera position offset.
                return LandingTarget(tag_id, tuple(self.frd_from_optical @ optical_m))
        return None
