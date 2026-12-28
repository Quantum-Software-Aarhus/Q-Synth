from typing import Optional
from collections import namedtuple
import networkx as nx

from qiskit import QuantumCircuit
from qsynth.Synthesizers.interfaces.circuit_synthesis_method import CircuitSynthesisMethod
from qsynth.Synthesizers.disable_unused_qubits_synthesizer import UnusedQubitsDisabled
from qsynth.Utilities.result import MappingResult
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.LayoutSynthesis.CountOptimal.circuit_utils import gate_get_qubit

# TODO: divide timeout period
# TODO: implement qubit permutation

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
        for slice in slices:
            result = self.base_synthesizer.run(
                slice,
                coupling_graph,
                timeout,
                bound_value
            )
            opt_circuit.compose(result.circuit, inplace=True)

        return MappingResult(circuit=opt_circuit, final_mapping=None)


    def get_horizontal_slices(self, circuit: QuantumCircuit) -> list[QuantumCircuit]:
        graph = nx.Graph()
        graph.add_nodes_from(range(circuit.num_qubits))
        for gate in circuit:
            if len(gate.qubits) == 2:
                q0 = gate_get_qubit(gate, 0)
                q1 = gate_get_qubit(gate, 1)
                graph.add_edge(q0, q1)
            elif len(gate.qubits) != 1:
                raise ValueError("Only 1- and 2-qubit gates are supported by HorizontalSlicer.")
        for c in nx.connected_components(graph):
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
        if self.output_qubit_permute:
            raise ValueError("Qubit permutation is not yet supported by HorizontalSlicer.")