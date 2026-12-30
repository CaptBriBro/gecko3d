"""Associative patterns of actual material changes, in body-local coordinates."""
import cadquery as cq


class FeaturePatternKernel:
    tolerance = 1e-6

    @classmethod
    def delta(cls, before, after):
        # Compute both differences: net volume alone would hide mixed changes.
        removed = before.cut(after).clean()
        added = after.cut(before).clean()
        rv, av = removed.Volume(), added.Volume()
        if rv > cls.tolerance and av > cls.tolerance:
            raise ValueError('Pattern: la sorgente aggiunge e rimuove materiale')
        tool, additive = (added, True) if av > cls.tolerance else (removed, False)
        if tool.Volume() <= cls.tolerance or not tool.isValid() or not tool.Solids():
            raise ValueError('Pattern: variazione di materiale sorgente nulla o non valida')
        return tool, additive

    @classmethod
    def apply(cls, shape, feature, delta):
        tool, additive = delta
        v, o = cq.Vector(*feature.vector), cq.Vector(*feature.origin)
        volume = tool.Volume()
        tolerance = max(cls.tolerance, volume * 1e-7)
        result = shape
        for i in range(1, feature.count):
            if feature.mode == 'linear':
                copy = tool.translate(v * i)
            elif feature.mode == 'circular':
                copy = tool.rotate(o, o + v, i * feature.angle_step)
            else:
                copy = tool.mirror(v, o)
            if not copy.isValid():
                raise ValueError(f'Pattern: copia {i} non valida')
            candidate = (result.fuse(copy) if additive else result.cut(copy)).clean()
            change = candidate.Volume() - result.Volume()
            if not additive:
                change = -change
            # No partial copies, overlaps or silent no-ops; source delta is exact.
            if abs(change - volume) > tolerance or change <= cls.tolerance:
                raise ValueError(f'Pattern: copia {i} senza effetto completo (sovrapposizione o materiale insufficiente)')
            if not candidate.isValid() or len(candidate.Solids()) != 1 or candidate.Volume() <= cls.tolerance:
                raise ValueError(f'Pattern: copia {i} non produce un unico solido valido')
            result = candidate
        return result
