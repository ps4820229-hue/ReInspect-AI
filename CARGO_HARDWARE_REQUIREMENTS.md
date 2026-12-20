# Cargo hardware requirements

No cargo attachment, payload capacity, load sensor, liquid containment or physical delivery capability is assumed by this application. A hardware declaration is separate from independent commissioning evidence. Physical dispatch remains disabled even after recording declarations.

Before a future cargo integration can be considered, independent commissioning must establish:

- Robot identity, floor association, physical material-delivery capability and suitable attachment installation.
- Verified maximum payload in kilograms and usable length/width/height in centimetres; unknown values block scheduling.
- Measured packaged material weight and dimensions, supported material category and correct quantity unit.
- Actual packed load fit, securing and containment. Per-item dimension checks do not prove that multiple items fit as a packed load; the independent packing attestation remains required.
- Load sensor availability as `true`, `false` or unknown. The software does not invent sensor readings or infer loaded cargo from a timer.
- Specific verified liquid approval and suitable verified liquid containment when relevant. Hazardous, flammable and unsecured materials cannot be approved.
- Reachable, mapped, active shared pickup and delivery checkpoints on the same floor, with independent location commissioning and no restriction.
- Genuine fresh robot status, measured battery above the configured threshold, and no incompatible queued/active mission or delivery reservation.
- Approved loading personnel and the intended authenticated recipient; their actual confirmations remain separate from fleet arrival.

The UI stores nullable measurements and explicit verification records in the cargo registry. It does not inspect USB devices, open Arduino serial ports, publish ROS velocity commands, configure Jetson hardware, install firmware, start navigation or enable motors. A future hardware team must conduct its separately authorised commissioning; those activities were not performed during this software audit.
