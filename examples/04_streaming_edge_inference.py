"""
Example 4: Streaming Edge / IoT Telemetry Simulation

Answers: "How does this plug into real-time smart-socket hardware or edge AI pipelines?"

Demonstrates:
- Streams simulated 0.5 Hz (every 2 seconds) noisy sensor packets
- Simulates BLE/MQTT telemetry from embedded microcontroller
- Sliding-window feature extractor + trained classifier
- Real-time risk alerts: NORMAL -> ELEVATED_THERMAL_LOAD -> LOCALIZED_HOTSPOT_ALERT
- Latency and false-alarm metrics under sensor noise and dropout

Generates: ./assets/demos/04_streaming_edge_inference.png
"""

import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
import time
from collections import deque
from dataclasses import dataclass
from typing import Optional, List, Dict
import json

import pandas as pd

from amputee_thermal_model import (
    ThermalSimulator,
    SubjectSpec,
    Geometry,
    LINER_LIBRARY,
    ThermalParameters,
    ActivityProfile,
    VirtualSubjectGenerator,
    DatasetGenerator,
    FeatureExtractor,
    ThermalClassifier,
    ModelConfig,
    LINER_ONLY_FEATURES,
)


@dataclass
class SensorPacket:
    """Simulated BLE/MQTT sensor packet from smart socket."""
    timestamp: float  # seconds since start
    sensor_id: str
    temperature: float  # degC
    humidity: Optional[float] = None  # %
    battery: Optional[float] = None  # %
    rssi: Optional[int] = None  # dBm
    sequence: int = 0
    crc_ok: bool = True


@dataclass
class RiskAlert:
    """Real-time risk alert from edge classifier."""
    timestamp: float
    risk_level: str  # NORMAL, ELEVATED_THERMAL_LOAD, LOCALIZED_HOTSPOT_ALERT
    probability: float
    features: Dict[str, float]
    sensor_ids: List[str]
    latency_ms: float


class SlidingWindowFeatureExtractor:
    """Extracts features from streaming sensor data using sliding windows."""
    
    def __init__(self, window_size_sec: float = 120.0, step_sec: float = 30.0,
                 sensor_map: Dict[str, str] = None):
        """
        Args:
            window_size_sec: Window duration for feature extraction
            step_sec: How often to compute features
            sensor_map: Maps sensor_id to feature name (e.g., "T_skin_intact")
        """
        self.window_size = window_size_sec
        self.step = step_sec
        self.sensor_map = sensor_map or {}
        self.buffer = {sid: deque() for sid in self.sensor_map}
        self.last_compute_time = -step_sec
        
    def add_packet(self, packet: SensorPacket) -> bool:
        """Add packet to buffer. Returns True if window is ready for feature extraction."""
        if packet.sensor_id not in self.buffer:
            return False
        
        self.buffer[packet.sensor_id].append({
            'time': packet.timestamp,
            'temp': packet.temperature,
        })
        
        # Clean old data
        cutoff = packet.timestamp - self.window_size
        while self.buffer[packet.sensor_id] and self.buffer[packet.sensor_id][0]['time'] < cutoff:
            self.buffer[packet.sensor_id].popleft()
        
        # Check if we should compute features
        if packet.timestamp - self.last_compute_time >= self.step:
            self.last_compute_time = packet.timestamp
            return True
        
        return False
    
    def extract_features(self) -> Dict[str, float]:
        """Extract features from current window."""
        features = {}
        
        for sensor_id, feature_name in self.sensor_map.items():
            data = list(self.buffer[sensor_id])
            if len(data) < 2:
                features[feature_name] = 0.0
                features[f'{feature_name}_rate'] = 0.0
                continue
            
            times = np.array([d['time'] for d in data])
            temps = np.array([d['temp'] for d in data])
            
            # Basic statistics
            features[feature_name] = np.mean(temps)
            features[f'{feature_name}_max'] = np.max(temps)
            features[f'{feature_name}_min'] = np.min(temps)
            features[f'{feature_name}_std'] = np.std(temps)
            
            # Rate of change (linear fit)
            if len(times) > 2:
                coeff = np.polyfit(times - times[0], temps, 1)
                features[f'{feature_name}_rate'] = coeff[0] * 60.0  # degC/min
            else:
                features[f'{feature_name}_rate'] = 0.0
        
        # Spatial differentials (if we have multiple sensors)
        if 'T_skin_intact' in self.sensor_map.values() and 'T_skin_localized' in self.sensor_map.values():
            features['skin_spatial_grad'] = (
                features.get('T_skin_localized', 0) - features.get('T_skin_intact', 0)
            )
        if 'T_liner_intact' in self.sensor_map.values() and 'T_liner_localized' in self.sensor_map.values():
            features['liner_spatial_grad'] = (
                features.get('T_liner_localized', 0) - features.get('T_liner_intact', 0)
            )
        
        return features


class StreamingEdgeClassifier:
    """Edge-deployable streaming classifier with alerting."""
    
    def __init__(self, classifier: ThermalClassifier, feature_names: List[str],
                 alert_thresholds: Dict[str, float] = None):
        self.clf = classifier
        self.feature_names = feature_names
        self.alert_thresholds = alert_thresholds or {
            'ELEVATED_THERMAL_LOAD': 0.4,
            'LOCALIZED_HOTSPOT_ALERT': 0.7,
        }
        self.alert_history = []
        
    def predict(self, features: Dict[str, float], stream_time_sec: float):
        """Predict risk from features.

        Returns (probability, latency_ms, alert) where alert is None when NORMAL.
        """
        # Build feature vector in correct order
        X = pd.DataFrame([[features.get(name, 0.0) for name in self.feature_names]],
                         columns=self.feature_names)

        start = time.perf_counter()
        prob = float(self.clf.predict_proba(X, feature_cols=self.feature_names)[0, 1])
        latency_ms = (time.perf_counter() - start) * 1000
        
        # Determine risk level
        risk_level = 'NORMAL'
        if prob >= self.alert_thresholds['LOCALIZED_HOTSPOT_ALERT']:
            risk_level = 'LOCALIZED_HOTSPOT_ALERT'
        elif prob >= self.alert_thresholds['ELEVATED_THERMAL_LOAD']:
            risk_level = 'ELEVATED_THERMAL_LOAD'
        
        # Only return alert if not NORMAL (or if we want all predictions)
        if risk_level != 'NORMAL':
            alert = RiskAlert(
                timestamp=stream_time_sec,
                risk_level=risk_level,
                probability=prob,
                features=features.copy(),
                sensor_ids=list(features.keys()),
                latency_ms=latency_ms,
            )
            self.alert_history.append(alert)
            return prob, latency_ms, alert

        return prob, latency_ms, None


def simulate_ble_telemetry(result, sensor_config: str, noise_std: float = 0.1,
                          dropout_rate: float = 0.02, sampling_hz: float = 0.5) -> List[SensorPacket]:
    """
    Simulate BLE/MQTT telemetry from thermal simulation results.
    
    Args:
        result: Thermal simulation result
        sensor_config: 'skin_interface', 'outer_liner', 'single_point'
        noise_std: Sensor noise standard deviation (degC)
        dropout_rate: Packet loss probability
        sampling_hz: Sampling frequency
        
    Returns:
        List of SensorPacket objects
    """
    packets = []
    seq = 0
    dt = 1.0 / sampling_hz
    
    # Interpolate simulation to packet timestamps
    t_packets = np.arange(0, result.time_min[-1] * 60, dt)  # seconds
    t_sim = result.time_min * 60  # seconds
    
    # Sensor mapping based on configuration
    if sensor_config == 'skin_interface':
        sensors = {
            'skin_intact_01': np.interp(t_packets, t_sim, result.T_skin_intact),
            'skin_localized_01': np.interp(t_packets, t_sim, result.T_skin_localized),
            'liner_intact_01': np.interp(t_packets, t_sim, result.T_liner_intact),
            'liner_localized_01': np.interp(t_packets, t_sim, result.T_liner_localized),
        }
    elif sensor_config == 'outer_liner':
        sensors = {
            'liner_intact_01': np.interp(t_packets, t_sim, result.T_liner_intact),
            'liner_localized_01': np.interp(t_packets, t_sim, result.T_liner_localized),
            'socket_01': np.interp(t_packets, t_sim, result.T_socket),
        }
    else:  # single_point
        sensors = {
            'liner_intact_01': np.interp(t_packets, t_sim, result.T_liner_intact),
        }
    
    for i, t in enumerate(t_packets):
        # Simulate dropout
        if np.random.random() < dropout_rate:
            continue
        
        for sensor_id, temps in sensors.items():
            temp = temps[i] + np.random.normal(0, noise_std)
            
            packet = SensorPacket(
                timestamp=t,
                sensor_id=sensor_id,
                temperature=temp,
                sequence=seq,
                crc_ok=True,
                rssi=-50 - int(np.random.exponential(20)),  # Simulate BLE RSSI
                battery=95 - int(t / 86400 * 5),  # Slow battery drain
            )
            packets.append(packet)
        
        seq += 1
    
    return packets


# Sensor map per hardware configuration: sensor_id -> feature base name
SENSOR_MAPS = {
    'skin_interface': {
        'skin_intact_01': 'T_skin_intact',
        'skin_localized_01': 'T_skin_localized',
        'liner_intact_01': 'T_liner_intact',
        'liner_localized_01': 'T_liner_localized',
    },
    'outer_liner': {
        'liner_intact_01': 'T_liner_intact',
        'liner_localized_01': 'T_liner_localized',
        'socket_01': 'T_socket',
    },
    'single_point': {
        'liner_intact_01': 'T_liner_intact',
    },
}

PRE_ULCER_CONDITIONS = ["diabetic_pre_ulcer", "pre_ulcer_hotspot"]


def stream_window_features(packets: List[SensorPacket], config: str,
                           window_size_sec: float = 120.0, step_sec: float = 30.0):
    """Run packets through the sliding-window extractor exactly as the edge device would.

    Returns a list of (stream_time_sec, feature_dict).
    """
    extractor = SlidingWindowFeatureExtractor(
        window_size_sec=window_size_sec, step_sec=step_sec, sensor_map=SENSOR_MAPS[config],
    )
    windows = []
    for packet in packets:
        if extractor.add_packet(packet):
            windows.append((packet.timestamp, extractor.extract_features()))
    return windows


def main():
    print("=" * 70)
    print("Example 4: Streaming Edge / IoT Telemetry Simulation")
    print("=" * 70)

    np.random.seed(0)  # reproducible sensor noise / dropout
    output_dir = Path("./assets/demos")
    output_dir.mkdir(parents=True, exist_ok=True)
    configs = ['skin_interface', 'outer_liner', 'single_point']

    # ----------------------------------------------------------------------
    # 1. Train edge classifiers on streamed sliding-window features
    # ----------------------------------------------------------------------
    print("\n[1] Training classifiers for edge deployment...")
    
    vsg = VirtualSubjectGenerator(seed=123)
    subjects = vsg.generate_cohort(
        n_per_condition=15,  # Reduced for speed
        conditions=["healthy"] + PRE_ULCER_CONDITIONS,
        t_ambient=25.0,
        rh=0.60,
    )
    
    sim = ThermalSimulator(t_eval=np.linspace(0, 35*60, 100))
    results = []
    for s in subjects:
        r = sim.simulate(s)
        r.subject_id = s.subject_id
        r.condition = s.condition
        results.append(r)

    # The edge model must be trained on the same features the device computes
    # from its sliding window, so stream every training subject through the
    # same telemetry + extractor pipeline (one model per sensor configuration).
    edge_models = {}
    for config in configs:
        rows = []
        for r in results:
            packets = simulate_ble_telemetry(r, config, noise_std=0.1,
                                             dropout_rate=0.02, sampling_hz=0.5)
            for t_sec, feats in stream_window_features(packets, config):
                row = dict(feats)
                row['subject_id'] = r.subject_id
                row['label'] = int(r.condition in PRE_ULCER_CONDITIONS)
                rows.append(row)
        df = pd.DataFrame(rows).fillna(0.0)
        feature_names = [c for c in df.columns if c not in ('subject_id', 'label')]

        clf = ThermalClassifier(model_config=ModelConfig(model_type="histgb", n_splits=3))
        cv_results = clf.cross_validate(df, feature_cols=feature_names, target_col='label',
                                        group_col='subject_id', compute_permutation=False)
        print(f"  {config}: {len(df)} windows, {len(feature_names)} features, "
              f"window-level CV accuracy = {cv_results.accuracy:.3f} +/- {cv_results.accuracy_std:.3f}, "
              f"macro F1 = {cv_results.macro_f1:.3f}")
        clf.train_full(df, feature_cols=feature_names, target_col='label', group_col='subject_id')
        edge_models[config] = (clf, feature_names)

    # ----------------------------------------------------------------------
    # 2. Select a held-out pre-ulcer subject for streaming demo
    # ----------------------------------------------------------------------
    print("\n[2] Selecting held-out pre-ulcer subject for streaming demo...")
    demo_spec = VirtualSubjectGenerator(seed=7).generate_cohort(
        n_per_condition=1, conditions=["diabetic_pre_ulcer"], t_ambient=25.0, rh=0.60,
    )[0]
    demo_result = sim.simulate(demo_spec)
    demo_result.subject_id = demo_spec.subject_id
    demo_result.condition = demo_spec.condition
    print(f"  Subject: {demo_result.subject_id}")
    print(f"  Condition: {demo_result.condition}")

    # ----------------------------------------------------------------------
    # 3. Simulate BLE telemetry for 3 sensor configurations
    # ----------------------------------------------------------------------
    print("\n[3] Simulating BLE telemetry (0.5 Hz, noise=0.1degC, 2% dropout)...")
    
    all_packets = {}
    
    for config in configs:
        packets = simulate_ble_telemetry(
            demo_result, config, 
            noise_std=0.1, dropout_rate=0.02, sampling_hz=0.5
        )
        all_packets[config] = packets
        print(f"  {config}: {len(packets)} packets generated")

    # ----------------------------------------------------------------------
    # 4. Run streaming inference
    # ----------------------------------------------------------------------
    print("\n[4] Running streaming edge inference...")
    
    streaming_results = {}
    
    for config in configs:
        print(f"  Processing {config}...")
        clf, feature_names = edge_models[config]
        
        edge_clf = StreamingEdgeClassifier(
            classifier=clf,
            feature_names=feature_names,
            alert_thresholds={'ELEVATED_THERMAL_LOAD': 0.4, 'LOCALIZED_HOTSPOT_ALERT': 0.7},
        )
        
        alerts = []
        feature_times = []
        feature_vectors = []
        predictions = []
        
        for t_sec, features in stream_window_features(all_packets[config], config):
            feature_times.append(t_sec / 60.0)  # minutes
            feature_vectors.append(features)
            
            prob, latency_ms, alert = edge_clf.predict(features, stream_time_sec=t_sec)
            predictions.append({'time': t_sec / 60.0, 'prob': prob, 'latency_ms': latency_ms})
            
            if alert:
                alerts.append(alert)
        
        streaming_results[config] = {
            'alerts': alerts,
            'feature_times': feature_times,
            'feature_vectors': feature_vectors,
            'predictions': predictions,
        }
        
        n_hot = sum(a.risk_level == 'LOCALIZED_HOTSPOT_ALERT' for a in alerts)
        print(f"    Windows scored: {len(predictions)}, alerts: {len(alerts)} "
              f"({n_hot} LOCALIZED_HOTSPOT_ALERT)")
        if alerts:
            first = alerts[0]
            print(f"      First alert: {first.risk_level} at {first.timestamp/60:.1f} min "
                  f"(p={first.probability:.3f}, latency={first.latency_ms:.2f} ms)")

    # ----------------------------------------------------------------------
    # 5. Compute metrics
    # ----------------------------------------------------------------------
    print("\n[5] Computing streaming metrics...")
    
    # Ground truth: when does hotspot differential exceed threshold?
    t_min = demo_result.time_min
    hotspot_diff = demo_result.T_skin_localized - demo_result.T_skin_intact
    true_alert_start = t_min[np.where(hotspot_diff > 0.5)[0][0]] if np.any(hotspot_diff > 0.5) else None
    print(f"  True hotspot onset (skin dT > 0.5 degC): "
          f"{'none' if true_alert_start is None else f'{true_alert_start:.1f} min'}")
    
    metrics = {}
    for config in configs:
        preds = streaming_results[config]['predictions']
        m = {'latency_min': None, 'false_alarms': None, 'inference_ms': None}
        if preds:
            times = np.array([p['time'] for p in preds])
            probs = np.array([p['prob'] for p in preds])
            m['inference_ms'] = float(np.mean([p['latency_ms'] for p in preds]))

            if true_alert_start is not None:
                # Detection latency (time from true onset to first alert > 0.7).
                # Negative = alert fired before the 0.5 degC skin differential.
                alert_times = times[probs > 0.7]
                if len(alert_times) > 0:
                    m['latency_min'] = float(alert_times[0] - true_alert_start)
                    print(f"  {config}: Detection latency = {m['latency_min']:.1f} min")
                else:
                    print(f"  {config}: No hotspot alert triggered")

                # False alarms: elevated-or-higher alerts before true onset
                m['false_alarms'] = int(np.sum(probs[times < true_alert_start] > 0.4))
                print(f"  {config}: False alarms (pre-onset): {m['false_alarms']}")
        metrics[config] = m

    # ----------------------------------------------------------------------
    # 6. Plot streaming results
    # ----------------------------------------------------------------------
    print("\n[6] Generating streaming visualization...")
    
    fig = plt.figure(figsize=(18, 14))
    gs = fig.add_gridspec(4, 3, hspace=0.5, wspace=0.3)

    colors = {
        'skin': '#e74c3c',
        'liner': '#3498db',
        'single': '#95a5a6',
        'normal': '#2ecc71',
        'elevated': '#f39c12',
        'hotspot': '#e74c3c',
    }

    # --- Top row: Raw sensor telemetry ---
    for i, config in enumerate(configs):
        ax = fig.add_subplot(gs[0, i])
        packets = all_packets[config]
        
        # Group by sensor
        sensor_data = {}
        for p in packets:
            if p.sensor_id not in sensor_data:
                sensor_data[p.sensor_id] = {'times': [], 'temps': []}
            sensor_data[p.sensor_id]['times'].append(p.timestamp / 60.0)
            sensor_data[p.sensor_id]['temps'].append(p.temperature)
        
        for sensor_id, data in sensor_data.items():
            if 'skin' in sensor_id and 'localized' in sensor_id:
                color, label = colors['skin'], 'Skin Hotspot'
            elif 'skin' in sensor_id:
                color, label = '#ff9999', 'Skin Intact'
            elif 'liner' in sensor_id and 'localized' in sensor_id:
                color, label = colors['liner'], 'Liner Hotspot'
            elif 'liner' in sensor_id:
                color, label = '#99ccff', 'Liner Intact'
            else:
                color, label = 'gray', 'Socket'
            
            ax.plot(data['times'], data['temps'], '.', color=color,
                   markersize=1, alpha=0.5, label=label)
        
        ax.set_xlabel('Time (min)', fontsize=10)
        ax.set_ylabel('Temperature (degC)', fontsize=10)
        ax.set_title(f'{config.replace("_", " ").title()}: Raw BLE Telemetry (0.5 Hz)', 
                    fontsize=11, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.set_ylim(30, 39)
        
        ax.legend(fontsize=8, loc='upper left', ncol=2, markerscale=8)

    # --- Second row: Real-time risk probability ---
    for i, config in enumerate(configs):
        ax = fig.add_subplot(gs[1, i])
        preds = streaming_results[config]['predictions']
        alerts = streaming_results[config]['alerts']
        
        if preds:
            times = [p['time'] for p in preds]
            probs = [p['prob'] for p in preds]
            
            ax.plot(times, probs, '-', color=colors['skin'], linewidth=1.5, alpha=0.8)
            
            # Alert thresholds
            ax.axhline(y=0.4, color=colors['elevated'], linestyle='--', alpha=0.7, 
                      label='Elevated Threshold (0.4)')
            ax.axhline(y=0.7, color=colors['hotspot'], linestyle='--', alpha=0.7,
                      label='Hotspot Threshold (0.7)')
            
            # Mark alerts
            for alert in alerts:
                color = colors['elevated'] if alert.risk_level == 'ELEVATED_THERMAL_LOAD' else colors['hotspot']
                ax.plot(alert.timestamp/60, alert.probability, 'o', color=color, 
                       markersize=10, markeredgecolor='white', markeredgewidth=1.5)
            
            # Ground truth
            if true_alert_start is not None:
                ax.axvline(x=true_alert_start, color='green', linestyle=':', linewidth=2,
                          label='True Hotspot Onset')
        
        ax.set_xlabel('Time (min)', fontsize=10)
        ax.set_ylabel('Risk Probability', fontsize=10)
        ax.set_title(f'{config.replace("_", " ").title()}: Real-Time Risk Stream', 
                    fontsize=11, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.set_ylim(-0.05, 1.05)
        ax.set_xlim(0, demo_result.time_min[-1])
        
        if i == 0:
            ax.legend(fontsize=8, loc='upper left')

    # --- Third row: Feature evolution ---
    for i, config in enumerate(configs):
        ax = fig.add_subplot(gs[2, i])
        fv = streaming_results[config]['feature_vectors']
        ft = streaming_results[config]['feature_times']
        
        if fv:
            # Plot key features
            if 'skin_spatial_grad' in fv[0]:
                ax.plot(ft, [f['skin_spatial_grad'] for f in fv], '-', color=colors['skin'],
                        linewidth=1.5, label='Skin Spatial Gradient')
            if 'liner_spatial_grad' in fv[0]:
                ax.plot(ft, [f['liner_spatial_grad'] for f in fv], '-', color=colors['liner'],
                        linewidth=1.5, label='Liner Spatial Gradient')
            if 'skin_spatial_grad' not in fv[0] and 'liner_spatial_grad' not in fv[0]:
                ax.plot(ft, [f.get('T_liner_intact_rate', 0) for f in fv], '-', color='gray',
                        linewidth=1.5, label='Liner Rate (degC/min)')
                ax.text(0.5, 0.08, 'No spatial reference sensor', transform=ax.transAxes,
                        ha='center', fontsize=9, color='gray')
            
            ax.axhline(y=0.5, color='orange', linestyle=':', alpha=0.7, label='Detection Threshold')
        
        ax.set_xlabel('Time (min)', fontsize=10)
        ax.set_ylabel('Feature Value', fontsize=10)
        ax.set_title(f'{config.replace("_", " ").title()}: Window Features (2-min)', 
                    fontsize=11, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8, loc='upper left')

    # --- Fourth row: Summary metrics ---
    ax4 = fig.add_subplot(gs[3, :])
    ax4.axis('off')
    
    # Build metrics table
    metrics_data = [
        ['Metric', 'Skin-Interface', 'Outer-Liner', 'Single-Point'],
        ['Packets Received', 
         str(len(all_packets['skin_interface'])),
         str(len(all_packets['outer_liner'])),
         str(len(all_packets['single_point']))],
        ['Alerts Generated',
         str(len(streaming_results['skin_interface']['alerts'])),
         str(len(streaming_results['outer_liner']['alerts'])),
         str(len(streaming_results['single_point']['alerts']))],
        ['Detection Latency (min)'] + [
            'No alert' if metrics[c]['latency_min'] is None else f"{metrics[c]['latency_min']:+.1f}"
            for c in configs],
        ['False Alarms (pre-onset)'] + [
            'N/A' if metrics[c]['false_alarms'] is None else str(metrics[c]['false_alarms'])
            for c in configs],
        ['Avg Inference Latency (ms)'] + [
            'N/A' if metrics[c]['inference_ms'] is None else f"{metrics[c]['inference_ms']:.2f}"
            for c in configs],
        ['Sensors'] + [str(len(SENSOR_MAPS[c])) for c in configs],
    ]
    
    table = ax4.table(cellText=metrics_data, loc='center', cellLoc='center',
                      colWidths=[0.25, 0.25, 0.25, 0.25])
    table.auto_set_font_size(False)
    table.set_fontsize(11)
    table.scale(1.2, 2)
    
    for i in range(4):
        table[(0, i)].set_facecolor('#34495e')
        table[(0, i)].set_text_props(weight='bold', color='white')
    for i in range(1, len(metrics_data)):
        for j in range(4):
            if j == 0:
                table[(i, j)].set_facecolor('#ecf0f1')
                table[(i, j)].set_text_props(weight='bold')
            else:
                table[(i, j)].set_facecolor('#f8f9fa')
    
    ax4.set_title('Streaming Edge Inference: Performance Summary', fontsize=13, fontweight='bold', pad=20)

    # Overall title
    fig.suptitle('Streaming Edge / IoT Telemetry Simulation\n'
                 'Real-Time Smart Socket Risk Alerting at 0.5 Hz (BLE/MQTT)',
                 fontsize=15, fontweight='bold', y=0.98)

    # Save
    fig.savefig(output_dir / "04_streaming_edge_inference.png", dpi=200, bbox_inches='tight')
    print(f"\nFigure saved to {output_dir / '04_streaming_edge_inference.png'}")

    # ----------------------------------------------------------------------
    # 7. Export sample telemetry as JSON (for hardware integration testing)
    # ----------------------------------------------------------------------
    print("\n[7] Exporting sample telemetry JSON...")
    
    sample_packets = all_packets['outer_liner'][:100]  # First 100 packets
    sample_json = {
        'device_id': 'SMART_SOCKET_001',
        'firmware_version': '2.1.0',
        'sampling_hz': 0.5,
        'sensors': [
            {
                'timestamp': p.timestamp,
                'sensor_id': p.sensor_id,
                'temperature': round(p.temperature, 2),
                'sequence': p.sequence,
                'rssi': p.rssi,
                'battery': p.battery,
            }
            for p in sample_packets
        ]
    }
    
    with open(output_dir / "sample_telemetry.json", 'w') as f:
        json.dump(sample_json, f, indent=2)
    print(f"  Sample telemetry saved to {output_dir / 'sample_telemetry.json'}")

    # ----------------------------------------------------------------------
    # 8. Summary
    # ----------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("STREAMING EDGE / IOT TELEMETRY SIMULATION COMPLETE")
    print("=" * 70)
    print(f"\nKey Results:")
    print(f"  - 0.5 Hz BLE telemetry simulated with 0.1degC noise, 2% dropout")
    print(f"  - Sliding 2-min window, 30-sec step feature extraction")
    for c in configs:
        m = metrics[c]
        lat = 'no alert' if m['latency_min'] is None else f"{m['latency_min']:+.1f} min vs onset"
        print(f"  - {c}: detection {lat}, pre-onset false alarms = {m['false_alarms']}")
    print(f"  - Mean inference latency (host CPU, HistGB): "
          f"{np.mean([m['inference_ms'] for m in metrics.values() if m['inference_ms'] is not None]):.2f} ms")
    print(f"  - Alert tiers: NORMAL -> ELEVATED_THERMAL_LOAD -> LOCALIZED_HOTSPOT_ALERT")
    print(f"  - Sample telemetry JSON exported for hardware integration testing")


if __name__ == "__main__":
    import numpy as np
    main()