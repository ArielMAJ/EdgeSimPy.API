"""
Records what happened in each step, in a compact format made for the viewer.

Things that never change (capacities, demands, the network) are stored once. Each frame
has only what can change, in the same order as the entity lists.
"""

import math
from statistics import mean

import edge_sim_py as esp

TRACE_VERSION = 1

UNPLACED, HOSTED, PLACING, MOVING = "unplaced", "hosted", "placing", "moving"

MAX_DECISIONS_PER_STEP = 200
MAX_DECISION_LENGTH = 300


class TraceRecorder:
    def __init__(self, simulator: esp.Simulator):
        self.simulator = simulator
        self.servers = list(esp.EdgeServer.all())
        self.services = list(esp.Service.all())
        self.users = list(esp.User.all())
        self.entities = self._describe_entities()
        self.frames: list[dict] = []
        self._decisions: list[str] = []
        self._omitted_decisions = 0
        self._previous_states: list[tuple] | None = None

    def add_decision(self, message: str) -> None:
        """Keeps something the algorithm logged, to be shown in the current step."""
        if len(self._decisions) < MAX_DECISIONS_PER_STEP:
            self._decisions.append(message.strip()[:MAX_DECISION_LENGTH])
        else:
            self._omitted_decisions += 1

    def record_step(self) -> None:
        states = [self._service_state(service) for service in self.services]
        requests = [self._requests_of(user) for user in self.users]
        self.frames.append(
            {
                "step": self.simulator.schedule.steps,
                "servers": [self._server_state(server) for server in self.servers],
                "services": states,
                "users": [
                    {"at": _coordinates(user), "requests": requests[index]}
                    for index, user in enumerate(self.users)
                ],
                "events": self._events(states),
                "decisions": self._decisions,
                "omittedDecisions": self._omitted_decisions,
                "stats": self._stats(states, requests),
            }
        )
        self._previous_states = states
        self._decisions, self._omitted_decisions = [], 0

    def result(self, **details) -> dict:
        return {
            "version": TRACE_VERSION,
            "run": details,
            "entities": self.entities,
            "frames": self.frames,
            "summary": self.summary(),
        }

    def summary(self) -> dict:
        # The first frame shows how it was before the simulation
        stats = [frame["stats"] for frame in self.frames[1:]]
        last = stats[-1]
        answered = sum(s["answered"] for s in stats)
        late = sum(s["late"] for s in stats)
        waiting = sum(s["waiting"] for s in stats)
        total_delay = sum(s["delaySum"] for s in stats)
        events = [event["type"] for frame in self.frames for event in frame["events"]]
        return {
            "steps": self.frames[-1]["step"],
            "servers": len(self.servers),
            "services": len(self.services),
            "users": len(self.users),
            "placedServices": last["placed"],
            "requests": answered + waiting,
            "answeredRequests": answered,
            "lateRequests": late,
            "waitingRequests": waiting,
            "onTimeRate": (
                round((answered - late) / (answered + waiting), 4)
                if answered + waiting
                else None
            ),
            "averageDelay": round(total_delay / answered, 2) if answered else None,
            "moves": events.count("moved"),
            "averagePower": round(mean(s["power"] for s in stats), 2),
        }

    # Entities

    def _describe_entities(self) -> dict:
        return {
            "servers": [
                {
                    "id": server.id,
                    "name": server.model_name or f"Server {server.id}",
                    "at": _coordinates(server),
                    "cpu": server.cpu,
                    "memory": server.memory,
                    "disk": server.disk,
                    "cloud": "cloud" in (server.model_name or "").lower(),
                    "switch": _switch_id(server),
                }
                for server in self.servers
            ],
            "services": [
                {
                    "id": service.id,
                    "name": service.label or f"Service {service.id}",
                    "cpu": service.cpu_demand,
                    "memory": service.memory_demand,
                    "app": service.application.id if service.application else None,
                    "users": [
                        user.id
                        for user in (
                            service.application.users if service.application else []
                        )
                    ],
                }
                for service in self.services
            ],
            "users": [
                {
                    "id": user.id,
                    "slas": {str(k): v for k, v in user.delay_slas.items()},
                    "apps": [app.id for app in user.applications],
                }
                for user in self.users
            ],
            "switches": [
                {"id": switch.id, "at": _coordinates(switch)}
                for switch in esp.NetworkSwitch.all()
            ],
            "links": [
                {
                    "id": link.id,
                    "between": [node.id for node in link.nodes],
                    "delay": link.delay,
                    "bandwidth": link.bandwidth,
                }
                for link in esp.NetworkLink.all()
            ],
        }

    # State of each step

    @staticmethod
    def _server_state(server: esp.EdgeServer) -> list:
        power = server.get_power_consumption() if server.power_model else 0
        return [
            server.cpu_demand,
            server.memory_demand,
            server.disk_demand,
            round(power, 2),
        ]

    @staticmethod
    def _service_state(service: esp.Service) -> list:
        """[state, current server, destination server]"""
        server = service.server.id if service.server else None
        if service.being_provisioned and service._migrations:
            target = service._migrations[-1]["target"].id
            return [MOVING if server is not None else PLACING, server, target]
        return [UNPLACED if server is None else HOSTED, server, None]

    def _requests_of(self, user: esp.User) -> list:
        """[application, delay or None while waiting, late, network path]"""
        requests = []
        for app in user.applications:
            key = str(app.id)
            step = str(self.simulator.schedule.steps)
            if not user.making_requests.get(key, {}).get(step, False):
                continue
            delay = user.delays.get(key)
            if any(s.server is None or not s._available for s in app.services):
                # EdgeSimPy only updates the delay when the user moves or the service
                # arrives, so it can be an old one while the service is on its way. It
                # also gives one to a service that runs nowhere, when the scenario
                # marks it as available from the start
                delay = None
            if delay is None or not math.isfinite(delay):
                requests.append([app.id, None, False, []])
                continue
            sla = user.delay_slas.get(key)
            path = [node for hop in user.communication_paths.get(key, []) for node in hop]
            requests.append([app.id, delay, sla is not None and delay > sla, path])
        return requests

    def _events(self, states: list) -> list[dict]:
        if self._previous_states is None:
            return []
        events = []
        for service, before, now in zip(self.services, self._previous_states, states):
            if before == now:
                continue
            finished_somewhere_new = now[1] != before[1] and now[1] is not None
            if finished_somewhere_new:
                events.append(
                    {
                        "type": "placed" if before[1] is None else "moved",
                        "service": service.id,
                        "from": before[1],
                        "to": now[1],
                    }
                )
            if now[0] in (PLACING, MOVING) and (now[2] != before[2]):
                events.append(
                    {
                        "type": "placing" if now[0] == PLACING else "moving",
                        "service": service.id,
                        "from": now[1],
                        "to": now[2],
                    }
                )
        return events

    def _stats(self, states: list, requests: list) -> dict:
        flat = [request for user in requests for request in user]
        delays = [request[1] for request in flat if request[1] is not None]
        edge = [
            server
            for server, info in zip(self.servers, self.entities["servers"])
            if not info["cloud"]
        ]
        capacity = sum(server.cpu for server in edge)
        return {
            "answered": len(delays),
            "waiting": len(flat) - len(delays),
            "late": sum(1 for request in flat if request[2]),
            "delaySum": round(sum(delays), 2),
            "averageDelay": round(mean(delays), 2) if delays else None,
            "placed": sum(1 for state in states if state[1] is not None),
            "moving": sum(1 for state in states if state[0] == MOVING),
            "edgeCpuUse": (
                round(sum(server.cpu_demand for server in edge) / capacity, 4)
                if capacity
                else 0
            ),
            "power": round(
                sum(s.get_power_consumption() for s in self.servers if s.power_model), 2
            ),
        }


def _coordinates(component) -> list | None:
    return list(component.coordinates) if component.coordinates else None


def _switch_id(server: esp.EdgeServer) -> int | None:
    station = server.base_station
    switch = station.network_switch if station else None
    return switch.id if switch else None
