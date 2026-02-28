#!/usr/bin/env python3
"""Design a reinforced concrete beam as per IS 456:2000 (limit state of flexure).

Assumptions:
- Rectangular, singly or doubly reinforced.
- Neutral axis within limits (as per Fe grade).
- For doubly reinforced design, compression steel is assumed to yield (approx.).
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from typing import Tuple


XU_MAX_BY_D = {
    250: 0.53,
    415: 0.48,
    500: 0.46,
}


@dataclass
class BeamInput:
    width_mm: float
    effective_depth_mm: float
    concrete_grade_mpa: float
    steel_grade_mpa: int
    ultimate_moment_knm: float
    cover_mm: float


@dataclass
class BeamResult:
    xu_max_mm: float
    mu_lim_knm: float
    ast_req_mm2: float
    ast_comp_mm2: float
    ast_total_mm2: float
    ast_min_mm2: float
    ast_max_mm2: float
    note: str


def _xu_max_ratio(fy: int) -> float:
    if fy not in XU_MAX_BY_D:
        raise ValueError(f"Unsupported steel grade {fy}. Choose 250, 415, or 500.")
    return XU_MAX_BY_D[fy]


def _mu_lim(fck: float, b: float, d: float, xu_max: float) -> float:
    """Limiting moment of resistance (N-mm)."""
    return 0.36 * fck * b * xu_max * (d - 0.42 * xu_max)


def _ast_singly(fck: float, fy: float, b: float, d: float, mu_nmm: float) -> float:
    """Solve for Ast for singly reinforced section using quadratic formulation."""
    # Mu = 0.87 fy Ast (d - 0.42 xu)
    # xu = (0.87 fy Ast) / (0.36 fck b)
    # Substitute to get quadratic in Ast.
    k1 = 0.87 * fy
    k2 = 0.87 * fy / (0.36 * fck * b)
    # Mu = k1 * Ast * (d - 0.42 * k2 * Ast)
    # => 0.42 k1 k2 Ast^2 - k1 d Ast + Mu = 0
    a = 0.42 * k1 * k2
    bq = -k1 * d
    c = mu_nmm
    disc = bq * bq - 4 * a * c
    if disc < 0:
        raise ValueError("No real solution for Ast; check inputs.")
    ast1 = (-bq - math.sqrt(disc)) / (2 * a)
    ast2 = (-bq + math.sqrt(disc)) / (2 * a)
    ast = min(ast1, ast2)
    if ast <= 0:
        ast = max(ast1, ast2)
    return ast


def design_beam(data: BeamInput) -> BeamResult:
    b = data.width_mm
    d = data.effective_depth_mm
    fck = data.concrete_grade_mpa
    fy = data.steel_grade_mpa
    mu_nmm = data.ultimate_moment_knm * 1e6
    xu_max = _xu_max_ratio(fy) * d
    mu_lim_nmm = _mu_lim(fck, b, d, xu_max)
    ast_min = 0.85 * b * d / fy
    ast_max = 0.04 * b * d

    if mu_nmm <= mu_lim_nmm:
        ast_req = _ast_singly(fck, fy, b, d, mu_nmm)
        ast_total = max(ast_req, ast_min)
        note = "Singly reinforced section (Mu within limiting capacity)."
        return BeamResult(
            xu_max_mm=xu_max,
            mu_lim_knm=mu_lim_nmm / 1e6,
            ast_req_mm2=ast_req,
            ast_comp_mm2=0.0,
            ast_total_mm2=ast_total,
            ast_min_mm2=ast_min,
            ast_max_mm2=ast_max,
            note=note,
        )

    # Doubly reinforced design (approx. compression steel yield)
    ast_lim = 0.36 * fck * b * xu_max / (0.87 * fy)
    mu2 = mu_nmm - mu_lim_nmm
    d_prime = data.cover_mm
    if d_prime <= 0 or d_prime >= d:
        raise ValueError("cover must be positive and less than effective depth.")
    ast_add = mu2 / (0.87 * fy * (d - d_prime))
    ast_comp = ast_add
    ast_total = ast_lim + ast_add
    note = "Doubly reinforced section (Mu exceeds limiting capacity)."
    return BeamResult(
        xu_max_mm=xu_max,
        mu_lim_knm=mu_lim_nmm / 1e6,
        ast_req_mm2=ast_lim,
        ast_comp_mm2=ast_comp,
        ast_total_mm2=ast_total,
        ast_min_mm2=ast_min,
        ast_max_mm2=ast_max,
        note=note,
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="RC beam design as per IS 456 (limit state of flexure)."
    )
    parser.add_argument("--b", type=float, required=True, help="Beam width b (mm).")
    parser.add_argument("--d", type=float, required=True, help="Effective depth d (mm).")
    parser.add_argument("--fck", type=float, required=True, help="Concrete grade fck (MPa).")
    parser.add_argument("--fy", type=int, required=True, help="Steel grade fy (MPa).")
    parser.add_argument(
        "--mu",
        type=float,
        required=True,
        help="Ultimate design moment Mu (kN-m).",
    )
    parser.add_argument(
        "--cover",
        type=float,
        default=50.0,
        help="Compression cover d' (mm) for doubly reinforced design.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    beam = BeamInput(
        width_mm=args.b,
        effective_depth_mm=args.d,
        concrete_grade_mpa=args.fck,
        steel_grade_mpa=args.fy,
        ultimate_moment_knm=args.mu,
        cover_mm=args.cover,
    )
    result = design_beam(beam)

    print("RC Beam Design (IS 456:2000)")
    print("--------------------------------")
    print(f"b = {beam.width_mm:.1f} mm, d = {beam.effective_depth_mm:.1f} mm")
    print(f"fck = {beam.concrete_grade_mpa:.1f} MPa, fy = {beam.steel_grade_mpa} MPa")
    print(f"Mu = {beam.ultimate_moment_knm:.3f} kN-m")
    print("")
    print(f"xu,max = {result.xu_max_mm:.2f} mm")
    print(f"Mu,lim = {result.mu_lim_knm:.3f} kN-m")
    print("")
    print(result.note)
    print(f"Ast (tension) required = {result.ast_req_mm2:.2f} mm^2")
    if result.ast_comp_mm2 > 0:
        print(f"Ast' (compression) required = {result.ast_comp_mm2:.2f} mm^2")
    print(f"Ast (total tension provided) = {result.ast_total_mm2:.2f} mm^2")
    print(f"Ast,min = {result.ast_min_mm2:.2f} mm^2")
    print(f"Ast,max = {result.ast_max_mm2:.2f} mm^2")


if __name__ == "__main__":
    main()
