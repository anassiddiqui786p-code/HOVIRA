"""
HOVIRA Biomechanical Hand Model & Coordinate Systems
Implements scale-invariant hand-centric local reference frame and 3D joint angle flexions.
"""
import math
from typing import List, Tuple, Dict, Optional
import numpy as np


class LandmarkIndex:
    WRIST = 0
    THUMB_CMC = 1
    THUMB_MCP = 2
    THUMB_IP = 3
    THUMB_TIP = 4
    INDEX_MCP = 5
    INDEX_PIP = 6
    INDEX_DIP = 7
    INDEX_TIP = 8
    MIDDLE_MCP = 9
    MIDDLE_PIP = 10
    MIDDLE_DIP = 11
    MIDDLE_TIP = 12
    RING_MCP = 13
    RING_PIP = 14
    RING_DIP = 15
    RING_TIP = 16
    PINKY_MCP = 17
    PINKY_PIP = 18
    PINKY_DIP = 19
    PINKY_TIP = 20


class Biomechanics:
    """Computes scale-invariant kinematics from 21 3D hand landmarks."""

    @staticmethod
    def compute_palm_scale(landmarks: np.ndarray) -> float:
        """
        Computes the palm scale distance D_palm = ||P_MIDDLE_MCP - P_WRIST||.
        Guarantees non-zero scale factor.
        """
        wrist = landmarks[LandmarkIndex.WRIST]
        middle_mcp = landmarks[LandmarkIndex.MIDDLE_MCP]
        scale = float(np.linalg.norm(middle_mcp - wrist))
        return max(scale, 1e-6)

    @staticmethod
    def compute_local_basis(landmarks: np.ndarray, is_left_hand: bool = False) -> Tuple[np.ndarray, np.ndarray, np.ndarray, float]:
        """
        Constructs an orthonormal hand-centric reference frame (u_hat, v_hat, w_hat).
        u_hat: Lateral axis across palm (Index to Pinky)
        v_hat: Longitudinal axis from Wrist to Middle MCP
        w_hat: Normal axis perpendicular to palm
        """
        wrist = landmarks[LandmarkIndex.WRIST]
        middle_mcp = landmarks[LandmarkIndex.MIDDLE_MCP]
        index_mcp = landmarks[LandmarkIndex.INDEX_MCP]
        pinky_mcp = landmarks[LandmarkIndex.PINKY_MCP]

        v_raw = middle_mcp - wrist
        palm_scale = float(np.linalg.norm(v_raw))
        if palm_scale < 1e-6:
            v_hat = np.array([0.0, 1.0, 0.0], dtype=np.float32)
            u_hat = np.array([1.0, 0.0, 0.0], dtype=np.float32)
            w_hat = np.array([0.0, 0.0, 1.0], dtype=np.float32)
            return u_hat, v_hat, w_hat, 1.0

        v_hat = v_raw / palm_scale

        if is_left_hand:
            u_trans = pinky_mcp - index_mcp
        else:
            u_trans = index_mcp - pinky_mcp

        u_trans_norm = np.linalg.norm(u_trans)
        if u_trans_norm < 1e-6:
            u_trans = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        else:
            u_trans = u_trans / u_trans_norm

        w_raw = np.cross(v_hat, u_trans)
        w_norm = np.linalg.norm(w_raw)
        if w_norm < 1e-6:
            w_hat = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        else:
            w_hat = w_raw / w_norm

        u_hat = np.cross(w_hat, v_hat)
        u_hat = u_hat / max(float(np.linalg.norm(u_hat)), 1e-6)

        return u_hat, v_hat, w_hat, palm_scale

    @classmethod
    def transform_to_local_frame(cls, landmarks: np.ndarray, is_left_hand: bool = False) -> Tuple[np.ndarray, float]:
        """
        Transforms 21 3D landmarks into a rotation-invariant, scale-invariant local frame.
        Origin at Wrist (P0), normalized by D_palm.
        Returns (landmarks_local, palm_scale).
        """
        u_hat, v_hat, w_hat, palm_scale = cls.compute_local_basis(landmarks, is_left_hand)
        wrist = landmarks[LandmarkIndex.WRIST]
        rel = landmarks - wrist  # Shape: (21, 3)

        R = np.vstack([u_hat, v_hat, w_hat])  # Shape: (3, 3)
        local_coords = (rel @ R.T) / palm_scale
        return local_coords, palm_scale

    @staticmethod
    def calculate_angle_3d(p_a: np.ndarray, p_b: np.ndarray, p_c: np.ndarray) -> float:
        """
        Calculates the interior 3D angle (in degrees) at joint B formed by vectors BA and BC.
        """
        v_ba = p_a - p_b
        v_bc = p_c - p_b

        norm_ba = np.linalg.norm(v_ba)
        norm_bc = np.linalg.norm(v_bc)

        if norm_ba < 1e-6 or norm_bc < 1e-6:
            return 0.0

        dot = np.dot(v_ba, v_bc) / (norm_ba * norm_bc)
        dot = max(-1.0, min(1.0, float(dot)))
        return math.degrees(math.acos(dot))

    @classmethod
    def compute_finger_flexion(cls, landmarks: np.ndarray, finger_index: int) -> float:
        """
        Calculates the total 3D flexion angle (in degrees) for a specific finger.
        finger_index: 0=Thumb, 1=Index, 2=Middle, 3=Ring, 4=Pinky.
        """
        if finger_index == 0:  # Thumb
            # Thumb joints: Wrist(0), CMC(1), MCP(2), IP(3), TIP(4)
            a1 = cls.calculate_angle_3d(landmarks[LandmarkIndex.WRIST], landmarks[LandmarkIndex.THUMB_CMC], landmarks[LandmarkIndex.THUMB_MCP])
            a2 = cls.calculate_angle_3d(landmarks[LandmarkIndex.THUMB_CMC], landmarks[LandmarkIndex.THUMB_MCP], landmarks[LandmarkIndex.THUMB_IP])
            a3 = cls.calculate_angle_3d(landmarks[LandmarkIndex.THUMB_MCP], landmarks[LandmarkIndex.THUMB_IP], landmarks[LandmarkIndex.THUMB_TIP])
            # Flexion is deviation from 180 (straight)
            flex = (180.0 - a2) + (180.0 - a3)
            return max(0.0, flex)
        else:
            base = 1 + finger_index * 4  # MCP
            p_wrist = landmarks[LandmarkIndex.WRIST]
            p_mcp = landmarks[base]
            p_pip = landmarks[base + 1]
            p_dip = landmarks[base + 2]
            p_tip = landmarks[base + 3]

            a_mcp = cls.calculate_angle_3d(p_wrist, p_mcp, p_pip)
            a_pip = cls.calculate_angle_3d(p_mcp, p_pip, p_dip)
            a_dip = cls.calculate_angle_3d(p_pip, p_dip, p_tip)

            # Sum of deflections from straight line (180 deg)
            flex_mcp = max(0.0, 180.0 - a_mcp)
            flex_pip = max(0.0, 180.0 - a_pip)
            flex_dip = max(0.0, 180.0 - a_dip)

            return flex_mcp + flex_pip + flex_dip

    @classmethod
    def compute_normalized_pinch_distance(cls, landmarks: np.ndarray, tip_a: int, tip_b: int) -> float:
        """
        Computes scale-invariant distance between two fingertips:
        d_norm = ||P_A - P_B|| / D_palm
        """
        palm_scale = cls.compute_palm_scale(landmarks)
        dist = float(np.linalg.norm(landmarks[tip_a] - landmarks[tip_b]))
        return dist / palm_scale

    @classmethod
    def compute_normalized_distance(cls, landmarks: np.ndarray, idx_a: int, idx_b: int) -> float:
        """
        Computes scale-invariant distance between any two landmarks:
        d_norm = ||P_A - P_B|| / D_palm
        """
        palm_scale = cls.compute_palm_scale(landmarks)
        dist = float(np.linalg.norm(landmarks[idx_a] - landmarks[idx_b]))
        return dist / palm_scale

    @classmethod
    def compute_finger_curl(cls, landmarks: np.ndarray, finger_index: int) -> float:
        """
        Calculates joint curl angle (in degrees) for a finger.
        For fingers 1-4 (Index to Pinky): sum of (180 - PIP_angle) + (180 - DIP_angle).
        For thumb (0): sum of IP and MCP joint deflections.
        0 deg = perfectly straight; 180+ deg = fully curled into fist.
        """
        if finger_index == 0:  # Thumb
            a2 = cls.calculate_angle_3d(landmarks[LandmarkIndex.THUMB_CMC], landmarks[LandmarkIndex.THUMB_MCP], landmarks[LandmarkIndex.THUMB_IP])
            a3 = cls.calculate_angle_3d(landmarks[LandmarkIndex.THUMB_MCP], landmarks[LandmarkIndex.THUMB_IP], landmarks[LandmarkIndex.THUMB_TIP])
            return max(0.0, 180.0 - a2) + max(0.0, 180.0 - a3)
        else:
            base = 1 + finger_index * 4
            pip = base + 1
            dip = base + 2
            tip = base + 3
            a_pip = cls.calculate_angle_3d(landmarks[base], landmarks[pip], landmarks[dip])
            a_dip = cls.calculate_angle_3d(landmarks[pip], landmarks[dip], landmarks[tip])
            return max(0.0, 180.0 - a_pip) + max(0.0, 180.0 - a_dip)

    @classmethod
    def compute_radial_extension_ratio(cls, landmarks: np.ndarray, finger_index: int) -> float:
        """
        Computes 3D distance ratio from wrist: ||P_tip - P_wrist|| / ||P_pip - P_wrist||.
        For extended finger: ratio >= 1.06.
        For folded finger: ratio <= 0.98.
        """
        if finger_index == 0:  # Thumb
            tip_dist = float(np.linalg.norm(landmarks[LandmarkIndex.THUMB_TIP] - landmarks[LandmarkIndex.INDEX_MCP]))
            palm_scale = cls.compute_palm_scale(landmarks)
            return tip_dist / palm_scale
        else:
            base = 1 + finger_index * 4
            pip = base + 1
            tip = base + 3
            d_tip_wrist = float(np.linalg.norm(landmarks[tip] - landmarks[LandmarkIndex.WRIST]))
            d_pip_wrist = float(np.linalg.norm(landmarks[pip] - landmarks[LandmarkIndex.WRIST]))
            return d_tip_wrist / max(1e-6, d_pip_wrist)
