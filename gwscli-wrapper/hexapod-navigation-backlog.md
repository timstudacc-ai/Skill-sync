# Hexapod navigation backlog

## Backlog

Hexapod navigation backlog 

[Unsupported paragraph element: horizontalRule]

- Research and introduction 	24h

Заметки к этой задаче в документах:

TODO:Оставить основные заметки по решению проблем, что остались в нлм

- Task_checklist

- docs_notes

## Workbook

Workbook

[Unsupported paragraph element: horizontalRule]

Frequently used commands

ros2 launch zed_wrapper zed_camera.launch.py camera_model:=zed

ros2 launch zed_display_rviz2 display_zed_cam.launch.py camera_model:=zed start_zed_node:=false

rosdep install --from-paths src -y --ignore-src

sudo sshfs -o allow_other,default_permissions oleh@192.168.1.165:/ ./jetson_mnt

Workaround for configuring the ethernet MTU

```

sudo nmcli device set eth0 managed no

sudo ip link set dev eth0 down

sudo ip link set dev eth0 mtu 9000

sudo ip link set dev eth0 up

sudo nmcli device set eth0 managed yes

ip link show eth0

```

2026--04 Basic examples launch 

Issue №1  nav_2brinup not found 

Solution: 

before launching any example

source /opt/ros/$ROS_DISTRO/setup.bash

source ~/nav2_ws/install/setup.bash

issue 2 - determining robot position in simulation

Solutions:

- Looking the baselink position relative to the map in the RVIZ gui

- Using ros command ros2 run tf2_ros tf2_echo map base_link

issue 3  - running multiple containers  

Fix: updated script file to run be able to attach vscode to the running container and to be able to launch multiple terminal sessions

2026-4-04 Basic examples launch

- The first issue that was met is that rolling (latest in development) version lacked slam toolbox package, so I have had to fallback to the jazzy version 

- The second problem was that even with slam and all bringup packages set up, robots want to move when you set a Goal pose to it. The reason was as it turned out that both cmd_vel and goal pose topics have had two types, which is forbidden in ROS2. The first was fixed by editing the rviz file and the nav2_params.yaml file, as well as modifying the launch script. The second it still not fixed

2026-4-04 Basic examples launch

- The problem with two types in goal_pose topic was solved without any effort, all by itself

- Changes in the configurational nav2_params.yaml file didn't actually changed anything. The problem was that all config file are read from /install directory. And to update config, you should build the package using colcon build and them source the install directory.

- I have tried to set different values of inflation radius. WIth too big values robot doesn't move because it thinks that everything around is an obstacle and with too low, it percepts that everything around is not an obstacle 

- MMPI controller with the Omni movement model did not work for the simulation, because turtlebot3 is not able to rotate freely in a 2D plane.

- Regulated Pure Pursuit - allow robot to move faster at the first glance

-  DWB controller - have the most configuration of all, I havent seen very muhc difference from RPP in the default configuration

2026-10-11 Basic ROS2 navigation implementation 

- The batch of the launch scripts have been written. Robot state publisher package is used to provide static transforms. It reads the urft or sdf (it can read both, bot for urdf it need special package installed (ros-$ROS_DISTRO-sdformat-urdf). Lauch script takes path to the world file and a robot description file as a CLI argument

- The ground segmentation layer provides capability for building the height aware costmap using 3D LIDAR.  This package and ground consistency costmap layer should be investigated more to determine how exact heigh for hexapod height couuld be resolved.

- IMU can be used to facilitate ground segmentation layer 

2026-11-11 Basic ROS2 navigation implementation 

- Urdf and gazebo compatibility problem

For gazebo simulation, urdf requires explicit modification with gazebo reference blocks. These blocks identify the sensors and the topic they will be publishing

- Thus. Topic name in gazebo bridge and the urdf should match exactly. BUt the caveat this that for some sensor types (for example lidar) gazebo automatically appends endi such as /points so your topic name is lidar_3d and the gazebo topic is lidar_3d/points. So always check the actual topic list and echo the topics to verify that they are working correctly. 

- Ground segmentation layer is not displayed correctly and obstacle detection is broken now - the problem is probably in wrong configuration and will be fixed.

2026-12-11 Basic ROS2 navigation implementation 

- Robot wasn't able to overcome obstacles 

Reason: misconfiguration of global costmap layer and local costmap layer. Local costmap  had an inflation layer while global didn't. Fixed by adding correct configuration to the global costmap layer 

- Project suddenly stopped to launch after config changed and committed

The problem: one key in YAML schema should have been a float number, while it was integer. Spending a lot of time diagnosing this one, at last, reverting commits one by one and testing the simulation helped. Should have seen the log from the node.

Takeaways from this: 

- Read logs carefully

- When problem happened after committing -revert even if you think it is not a reason 

- Active task: sensor fusion - there should be two nodes. ONe should publish only odometry and second only transform. Fusion cannot be done that easily. Another package for converting lidar reading into odometry should be used. Because robot localization can only fuse dormitory type messages. And then this odometry source should be used for fusion 

2026-13-11 Sensor fusion implementation

- If I have other repositories inside a repository, I should create git submodules and link to them.

- robot_localization conflicted with the gazebo bridge, causing issues where the robot cannot localize itself in space. Fix: only one entity should publish.

- Should SLAM and robot_localization use the same base frame to avoid getting out of sync?

- Need to study the difference between odom -> base_link and base_footprint in more detail. Need to ask a question on the ROS forum. 

- SLAM built the map incorrectly due to improper conversion of the 3D lidar scan. in 2D. Realized this because the map was only built when there were obstacles within the radius, and the scan points were plotted accordingly. The floor was not included in the scan (need to clarify if this is correct and whether the LiDAR scan should capture the floor).

2026-16-11 Sensor fusion implementation

- The robot started jiggling weirdly in the simulation because his position in the odom and map frame constantly drifts. My initial presumption was that this is because simulation now doesn't publish robot position and instead robot localization package doing this. But this premise turned out to be false. I need to verify whether it was present in previous revisions and why

- I need to verify what layer needs to be used for both costmaps 

- I need to verify appropriate lidar scan range for the pcl to laserscan 

- With sensor fusion slam fails to compute the odom pose. My presumption that it is because of the sensor frame misalignment between modules. Different modules uses base_link vs base_footprint. Needs to be verified 

Base footprint is a better choice for the legged robots. Because it provides a stable two dimensional plane instead of the unstable base_link, which can tilt during gait.

- Two EKF nodes were constantly publishing to the odometry topic concurrently. Fix: redirected ekf_tf node that is responsible for publishing the odom->base_footprint transform to publishing into dummy odometry topic

- Problem 5 was a special case of the general problem. odom->base_footprint transforms have been published by different nodes/entities: Two EKF nodes, kiss ICP node, odometry hexapod node. This caused severe uncertainty in robot position. For the kiss ICP reading in particular, because odom->baselink form this pose is subject to discrete jumps.

- Now the only thing that need to be verified is the exact configuration. What exact true/ false combination to set (still not verified)

   odom0_config: [false, false, false,

                     false, false, false,

                     true, true, false,

                     false, false, true,

                     false, false, false]

       imu0: /imu

       imu0_config: [false, false, false,

                     false, false, false,

                     false, false, false,

                     false, false, true,

                     false, false, false]

2026-17-11 Ground consistency layer investigation

- I coined a way to compensate for a trunk sway. Custom nodes should compute and publish base_link->base_footprint transform. And then the controller should somehow use it. 

Hexapod may be fine with just a static transform 

- The ground consistency layer contains N cells, each cell having a resolution derived form the costmap configuration. For each cell we compute:

- Average ground height 

- Maximum height of the obstacle in the cell

- Minimum height of the obstacle in the cell

- NO information about obstacle location within the cell

- Step height drive as cell.obstacle_min_height - ground_avg

- Obstacle height drive as cell.obstacle_max_height - ground_avg;

Each cell whose step height < min_cleareace(robot ability to step) marked as lethal Each cell whose obstacle height is more than robot height is marked as free. 

- Preimilinary decision -  do not implement custom costmap plugin. Instead - modify the existing plugin to publish the height related data to the special ROS2 topic. Then create a dedicated ROS2 node, which will construct grid_map message and will publish it to the corresponding topic. OR use the dedicated plugin located at link

2026-18-11 Ground consistency layer investigation

- Now I determined that base_footprint frame is useless, unless we provide dynamic base_link to base_footprint transform. So it is better to use base_link as a reference frame

- For pcl_to_laserscan it is better to use the base_scan as a base frame, because then it is easier to configure the minimum/maximum range of the laser scan

- For robot localization, the world's frame parameter changes the mode. world_frame = odom is designed for odometry publishing while world_frame = map is needed when you either fuse the discrete odometry source or when you use robot_localization as your primary localization system.

- Robot localization should not fuse global SLAM pose

- You should not set two_d_mode = true on non planar environment, and also I should verify the imu configuration matrix

2026-19-11 ZED camera set up

- I have understood that i can use second ekf node for map->odom transform and ditch the SLAM and pcl_to_laserscan entirely, this would  reduce computational demands

- ZED camera on hos PC requires cuda, which requires NVIdia GPU. 

- NVIDIA jestion IP is 192.168.1.165

- To determine Ip, you should login with serial terminal first, then run hostname -I

- To set up ssh, you should install vino package on the board

- For camera which connects via usb - I don't need special drivers, they work via USB 3.0

2026-20-11 ZED SKD dependency resolving

Current board state (20-11) 

- ubuntu 20.04 - cat /etc/os-release

- ROS2 - foxy (EOL) -

- ZED SDK - 5.1.2 -  /usr/local/zed/tools/ZED_Explorer -v

- Jetpack - 5.1.6-b5 -apt-cache policy nvidia-jetpack

- LT 35.6

The problem

ZED SDK 5.1.2 incompatible with zed-ros2-wrapper 5.1.2 and zed-ros2-wrapper is not compatible with ros2 foxy. ZED SDK 5.1.2 is not compatible with ZED SDK 5.1.2.

So there are two solutions: 1. Downgrade SKD and  zed-ros2-wrapper to 4.0.x version and keep foxy distribution 

2. Install and build ros2 humble form source (for humble no apt packages available for ubuntu 20.04), then all subsequent packages would require to be build from source  

Humble is still supported, while foxy is already end of life, also using foxy would require major modification to the project, so I will probably go with the build form source humble solution in long term, I may downgrade to the for short term test. 

Secondary problems 

Build on the jetson xavier nx takes very long, it took half a day to build the ros2 foxy zed-wrapper

Long term solution 

Cross compile the container locally using QEMU and docker (listed in documentation how suitable solution.Base my container on jetson specific humble image, and install ZED SDK and ZED ros wrapper inside it, the pull this container on the jetson machine  

2026-23-11 ZED SKD from source building

Even on an x86 host using QEMU building ROS2 humble from source is painfully slow. So now I doubt whether it was a good idea to use QEMU to cross-build docker images. 

I will build nav2 on jetson directly and will compare the speed. Also I should try building on host, but using not a QEMU, but an aarch64 cross-compiler and compare speed as well. \

It seems to be building MUCH MORE FASTER on the NVIDIA JETSON rather than on x86 x64 host. 

The reason was found. Jetson Xavier NX was operating in 2 cores 10W mode. So it utilized only 2 CPU’s of 6, and they were on lower frequency.

I changed the mode to MODE_20W_6CORE. So that board started to utilize all 6 cores at maximum frequency. Also according to the datasheet the board can withstand up to 19V of input voltage. I increased input voltage to 18 to increase power provided by the source.

Tomorrow the build should be finished on board. And also i will test cross-compilation workflow on x86 x64 host.

Should have runned the build on the host right away, then I could notice cores underutilization.

Takeaway: QEMU is painfully slow, because it programmatically converts x86 instructions to the ARM64 instructions. Building on host Architecure (even though it has 2 times less CPU’s. Is faster). Cross compilation will be tested  

2026-24-11 ZED SKD from source building continue

- Now I run docker with RUN --mount=type=cache,target=/tmp/colcon_cache flag. So that if a build is interrupted while it was running, the new build will not start over again. 

- I need to try ccache mixin as well/  

- Now I build without the symlink-install flag, because it should be run not while building a container but inside the running container, so that symlinks are installed in the persistent storage and not in a volatile docker read only environment.

- After 3 hours the build rclpy package failed. Because python has been resolved from the zed sdk base image (python 2.7 instead of python3). Fix: install python3 before running the container image. 

- I have also added –packages-skip flags for packages that are certainly will not run on the board. “Don’t pay for what you are not using”

- The image was finally built. Because my script executes “Create once, then only run” container policy, initially the old stale image runned, I had to remove it 

2026-25-11 ZED SKD and ROS wrapper bring up.

- during colcon buid and rosdep update the following error arised PermissionError: [Errno 13] Permission denied: '/usr/local/lib/python3.8/dist-packages/urllib3-2.2.3.dist-info'"

Fix - Grant permanent permission in the docker container 

chmod -R a+rX /usr/local/lib/python3.8/dist-packages

- Since ros2-humble was built from source, some packages that are zed-ros2-wrapper dependency should be manually pulled and build from source as well, and for these packages. their dependencies should be installed as well. 

- Docker on x86 host also should be rebuild from humble image, because this is image for the jetson 

- The camera finally brings up. Initially RVIZ printed warning that Stereo Messages is not supported, but it turned out that this warning is standard 

- The camera failed to start, because 

```[component_container_isolated-2] (Argus) Error FileOperationFailed: Connecting to nvargus-daemon failed: No such file or directory (in src/rpc/socket/client/SocketClientDispatch.cpp, function openSocketConnection(), line 204)```

Soccer failed to open. Probably because /tmp folder is not mounted into the container. Verifying that 

This turned out to be true. Takeaway: it is always better to mount folders such as /dev /tmp into docker, because they are frequently used

2026-24-11 ZED camera bring up

- Camera Advertizes its topic, but doesn't publish anything to them. Two theories:

- I didn't use sim time

- Incompatible QoS form rviz2 subscription

- Wrong dds implementation on either host or jetson. Untuned network parameters 

Both need verification 

ZED stereo node required Quality of Service configuration cheat sheet.

Compatibility of Durability QoS

| Publisher | Subscriber | Connection | Result |
| --- | --- | --- | --- |
| Volatile | Volatile | Yes | Volatile |
| Volatile | Transient local | No | - |
| Transient local | Volatile | Yes | Volatile |
| Transient local | Transient local | Yes | Transient local |

Compatibility of QoS reliability profiles:

| Publisher | Subscriber | Connection | Result |
| --- | --- | --- | --- |
| Best effort | Best effort | Yes | Best effort |
| Best effort | Reliable | No | - |
| Reliable | Best effort | Yes | Best effort |
| Reliable | Reliable | Yes | Reliable |

- The reason for absent publishing was indeed an incompatible QOS. BUt now the communication between camera and ROS2 is very insatiable. The fix is: Network parameter tuning, changing the Middleware implementation.

- Changed the middleware implementation to the  rmw-cyclonedds-cpp - didnt help 

- VERIFIED: Zed node published messages! But host PC RVIZ dosent receive it 

ros2 topic hz /zed/zed_node/point_cloud/cloud_registered - on host silent, while on ZED it is actively publishing

Next step is network parameters configuration tuning

2026-27-11 ZED camera bring up

- I continued to tune network parameters, so that messages at least arriving at acceptable frequency. 

- First, the kernel parameters on both machines were tuned outside the docker container, because docker runs with argument net=host.

Parameters that have been tuned 

net.ipv4.ipfrag_time=3 -  so that particle UDP request do not fill kernel buffer

# ipfrag_high_thresh: 128 MB, default is 4194304 B (4 MB)

net.ipv4.ipfrag_high_thresh=134217728 - increased packet size for high payload images

# Increase the maximum receive buffer size for network packets

# rmem_max: 2 GiB, default is 208 KiB

net.core.rmem_max=2147483647 

- cyclonedds were installed as a dds implementation. The configuration was added to the /etc/cyclonedds.xml owned by root and can be read by everyone

- The most important communication protocol between Host Pc and JEtson was switched from wifi to ethernet. This was done because of the wifi limitation on the MTU (1500 bytes).  The MTU was switched to the (9000 bytes). After that acceptable and reliable image and depth map transmission was achieved. 

- The possible integration into the hexapod project has been investigated. The camera measurements could be used to fuse global robot positon (derived from map->odom). Caveat: if multiple sensor sources are used to fuse the global position, then one (most reliable)  should be set as a differential=false and  others should augment the first with differential=true. Differential parameter makes ekf node to subtract measurement at time (t) form (t - 1) and convert delta t into velocity. There always should be at least one non-differential node, because if all nodes are differential, there is no way to detect the drift of the map over time. 

TODO: Verify how map drift is compensated (if compensated) in regular slam and in fused ekf nodes. 

- ZED node published odometry as well, and this odometry could be used to fuse with other odometry sources as well. 

2026-30-11 ZED camera integration 

- It is not necessary to use ethernet if I am only fusing pose and odometry from the camera. 

- The main question of the day: ekf_node fuses camera pose and odometry, which are subject to the discrete jumps. Then world_frame should be set to the map. BUT then, odom pose will be computed in the map frame. Whether this is acceptable and reliable that odom pose is computed in the map frame - is questionable. 

- Question about the matrix ekf configuration have been solved 

   odom1_config: [true,  true,  true,  # X, Y, Z

              false,  false,  false,  # Roll, Pitch, Yaw

              false, false, false, # Vx, Vy, Vz

              false, false, false,  # Vroll, Vpitch, Vyaw

              false, false, false] # Ax, Ay, Az

Now I know exactly what each parameter mean and main caveats:1. It is not recommended to fuse the same data from multiple sensors in a single ekf node. if X Y Z or acceleration form one sensor disagrees with another sensor, then ekf will be oscillating, thus adding noise to the odometry. 

2. I should learn whether simply not allowing fusing the same data from multiple sensors is enough and that there is no need in differential sensors.

3. Hexapod gait and core packages are not launching - should verify why

- I still need to provide camera in the urdf file so that ground segmentation layer knows the offset between camera frame and base_link

- I need to identify how to automate project documentation updating and memory updating. 

- Today I have had to repeat the process of identifying dependencies because previously I haven't baked dependencies in the dockerfile. Takeaway- base dependencies ot the dockerfile 

2026-30-11 ZED camera integration 

-  Camera worked after I have provided base_link->zed_camera transformation

- There was  a problem with odometry and global pose fusing. Fusing linear acceleration from IMU leads to a severe drift of robot pose in odom frame - which breaks everything.

Don't use Linear acceleration from IMU for fusing

- base_link to camera transform should be static, in real scenarios robot will be rotating, and the camera will be rotating with him

In the real scenario the camera will stay in place. The robot will be rotating. Thus the camera angle will change

Active question 2: What source to use for linear acceleration so that the robot position does not drift?

Right now the only real odometry source that can provide acceleration is /imu topic, but the acceleration fusing lead to severe robot drift. The correct fix is probably implement the filtration of the acceleration

	  

Active question 3: Navigation in mapless environment. The only map that is build is global and local round consistency map.   

We are fine without a map. The robot was not responding because NAV2 simulation was using real time instead of sim time.FIX: set use sim time explicitly on all nodes. This problem occurred because of the version transition 

Active question 4 : Local costmap rolls awkwardly

Answer:  I think because camera is real and robot is simulated 

The main question of the day: ekf_node fuses camera pose and odometry, which are subject to the discrete jumps. Then world_frame should be set to the map. BUT then, odom pose will be computed in the map frame. Whether this is acceptable and reliable that odom pose is computed in the map frame - is questionable. - This question is still present. Documentation does not give a direct answer. I will keep world_frame = map node to publish odometry. 

This requires test on real robot, but I think that yes, it is fine. 

2026-1-12 ZED camera integration fine-tuning 

- There was an issue with filter node, because of the version switch and underlying point cloud implementation change filter node had to be refactored. 

- The lidar simulation node was activating and publishing to the raw cloud node unconditionally. fixed by remapping lidar 3d simulation topic if use_lidar flag is false 

- Learned about git submodules. 

Basic git submodules operations:

- git submodule add url # adds submoudle, edit ,gitmodules automatically 

- git submodule update --init --recursive 

- git submodule sync --recursive - when submodule upstream url changes 

- git submodule update --remote # getches remote changes

- Retrospection : I was resolving dependencies one-by-one following the next steps 

build project

one package fails 

resolve dependency

continue build

I should have resolved all dependencies at once (invoke rosped install and see what apt packages are missing and should be built form source)

Also there were some packages that are not required by my application. I should have identified them and simply excluded them from the build. Seems obvious but I didn't do that for some reason

2026-3-12 ZED camera integration retrospection

- Learned in more detail about Launch API. Created skill for agents to develop python launch pipelines. Then launched a test case and iteratively improved the skill. 

- Then suddenly the simulation stopped publishing into a gazebo /clock topic. As it turned out it was because of the stale gazebo process. Found this by reading launch logs. The message stated that there is another publisher in clock topic. Should add mention about this in the next debug skill. “There could be stale simulation processes”
