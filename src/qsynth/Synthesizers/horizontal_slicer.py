# Jaco van de Pol, Dec 2026, Aarhus

from typing import Optional
from collections import namedtuple
import rustworkx as rx

from qiskit import QuantumCircuit
from qsynth.Synthesizers.interfaces.circuit_synthesis_method import CircuitSynthesisMethod
from qsynth.Synthesizers.disable_unused_qubits_synthesizer import UnusedQubitsDisabled
from qsynth.Utilities.result import MappingResult
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.circuit_utils import add_trailing_swaps, remove_zero_cost_swaps
from qsynth.LayoutSynthesis.CountOptimal.circuit_utils import gate_get_qubit

# TODO: divide timeout period

'''
Split a circuit into horizontal slices.
Each horizontal slice will be synthesized independently by the base synthesizer.
Use allow_ancillary_qubits=False to reduce the number of qubits per slice.

'''
class HorizontalSlicer(CircuitSynthesisMethod):
    def __init__(
            self,
            base_synthesizer: CircuitSynthesisMethod,
            allow_ancillary_qubits: bool = False,
            verbose: int = -1,
    ):
        super().__init__(base_synthesizer.output_qubit_permute)
        self.verbose = verbose
        self.allow_ancillary_qubits = allow_ancillary_qubits
        if self.allow_ancillary_qubits:
            self.base_synthesizer = base_synthesizer
        else:
            self.base_synthesizer = UnusedQubitsDisabled(base_synthesizer)

    '''
    Support the same gates as the base synthesizer.
    '''
    def gate_set_includes(self, gate) -> bool:
        return self.base_synthesizer.gate_set_includes(gate)

    def get_circuit_hardness(self, circuit: QuantumCircuit) -> tuple:
        """
        TODO: maybe return the hardest component?
        """
        return circuit.num_qubits, circuit.size()

    def run(self,
            circuit: QuantumCircuit,
            coupling_graph: Optional[CouplingGraph] = None,
            timeout: Optional[int | float] = 600,
            bound_value: Optional[int] = None
    ) -> MappingResult:
        self.test_parameters(circuit, coupling_graph, timeout, bound_value)
        opt_circuit = QuantumCircuit(circuit.num_qubits)
        slices = self.get_horizontal_slices(circuit)
        for num, slice in enumerate(slices):
            if self.verbose >= 0:
                print(f"Horizontal slice {num}")
            result = self.base_synthesizer.run(
                slice,
                coupling_graph,
                timeout,
                bound_value
            )
            add_trailing_swaps(result.circuit, result.final_mapping)
            opt_circuit.compose(result.circuit, inplace=True)

        if self.base_synthesizer.output_qubit_permute:
            # we remove zero-cost swaps, mapping can change with swap removal:
            opt_circuit, post_mapping = remove_zero_cost_swaps(opt_circuit, circuit.num_qubits)
        else:
            post_mapping = None
        return MappingResult(circuit=opt_circuit, final_mapping=post_mapping)


    def get_horizontal_slices(self, circuit: QuantumCircuit) -> list[QuantumCircuit]:
        graph = rx.PyGraph()
        graph.add_nodes_from(range(circuit.num_qubits))
        for gate in circuit:
            if len(gate.qubits) == 2:
                q0 = gate_get_qubit(gate, 0)
                q1 = gate_get_qubit(gate, 1)
                graph.add_edge(q0, q1, None)
            elif len(gate.qubits) != 1:
                raise ValueError("Only 1- and 2-qubit gates are supported by HorizontalSlicer.")
        for c in rx.connected_components(graph):
            subcircuit = QuantumCircuit(circuit.num_qubits)
            for gate in circuit:
                if gate_get_qubit(gate, 0) in c:
                    subcircuit.append(gate)
            yield subcircuit

    def test_parameters(
            self,
            circuit: QuantumCircuit,
            coupling_graph: Optional[CouplingGraph],
            timeout: Optional[int | float],
            bound_value: Optional[int]
    ):
        if bound_value is not None:
            raise ValueError("Bound value is not supported by HorizontalSlicer.")
        if coupling_graph is not None and self.base_synthesizer.output_qubit_permute:
            raise ValueError(
                f"Horizontal slicing does not support running with both layout restrictions and qubit permutation (W+R).")
