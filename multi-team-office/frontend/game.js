// Multi-Team Office - 游戏逻辑（基于 Star-Office-UI）
// 支持多团队、Agent 走动、状态切换

const config = {
    type: Phaser.AUTO,
    width: 1280,
    height: 2000,
    parent: 'game-canvas',
    pixelArt: true,
    backgroundColor: '#1a1a2e',
    physics: {
        default: 'arcade',
        arcade: { gravity: { y: 0 }, debug: false }
    },
    scene: {
        preload: preload,
        create: create,
        update: update
    }
};

let game;
let teams = {}; // team_id -> { room, agents }

// Agent 状态到区域的映射
const STATE_TO_AREA = {
    idle: 'breakroom',
    thinking: 'writing',
    working: 'writing',
    reviewing: 'writing',
    error: 'error'
};

// 区域位置配置（相对于房间）
const AREA_POSITIONS = {
    breakroom: [
        { x: 100, y: 150 },
        { x: 150, y: 180 },
        { x: 200, y: 160 }
    ],
    writing: [
        { x: 300, y: 150 },
        { x: 350, y: 180 },
        { x: 400, y: 160 }
    ],
    error: [
        { x: 50, y: 200 }
    ]
};

// 状态颜色
const STATE_COLORS = {
    idle: 0x48bb78,
    thinking: 0xf6ad55,
    working: 0x667eea,
    reviewing: 0x4299e1,
    error: 0xfc8181
};

function preload() {
    // 加载房间背景
    for (let i = 1; i <= 4; i++) {
        this.load.image(`room_${i}`, `/assets/rooms/big_workplace${i}.jpg`);
    }

    // 加载角色精灵
    const characters = ['boy2', 'boy3', 'boy4', 'boy5', 'girl1', 'girl2', 'girl3', 'girl4'];
    characters.forEach((char, index) => {
        this.load.image(`char_${index}`, `/assets/characters/${char}.png`);
    });
}

function create() {
    game = this;
    console.log('Phaser game initialized');

    // 创建标题
    this.add.text(640, 30, '多团队协作办公室', {
        fontSize: '28px',
        fill: '#ffffff',
        fontWeight: 'bold'
    }).setOrigin(0.5);

    // 定期更新团队状态
    this.time.addEvent({
        delay: 2000,
        callback: updateAllTeams,
        loop: true
    });
}

function update(time, delta) {
    // 更新所有 Agent 的移动和动画
    Object.values(teams).forEach(team => {
        if (team.agents) {
            Object.values(team.agents).forEach(agent => {
                updateAgentMovement(agent, time, delta);
            });
        }
    });
}

// 创建房间
function createRoom(teamData, index) {
    const roomX = 50 + (index % 2) * 640;
    const roomY = 100 + Math.floor(index / 2) * 360;
    const roomWidth = 600;
    const roomHeight = 340;

    // 房间背景图
    const bgIndex = (index % 4) + 1;
    const roomBg = game.add.image(roomX + roomWidth / 2, roomY + roomHeight / 2, `room_${bgIndex}`);
    roomBg.setDisplaySize(roomWidth, roomHeight);
    roomBg.setAlpha(0.8);
    roomBg.setDepth(0);

    // 房间边框
    const border = game.add.rectangle(
        roomX + roomWidth / 2,
        roomY + roomHeight / 2,
        roomWidth,
        roomHeight
    );
    border.setStrokeStyle(3, 0x667eea);
    border.setDepth(1);

    // 房间名称
    const nameText = game.add.text(
        roomX + roomWidth / 2,
        roomY + 20,
        teamData.name,
        {
            fontSize: '20px',
            fill: '#ffd700',
            fontWeight: 'bold',
            backgroundColor: '#1a1a2e',
            padding: { x: 10, y: 5 }
        }
    ).setOrigin(0.5);
    nameText.setDepth(10);

    return {
        team_id: teamData.team_id,
        name: teamData.name,
        x: roomX,
        y: roomY,
        width: roomWidth,
        height: roomHeight,
        background: roomBg,
        border: border,
        nameText: nameText,
        agents: {}
    };
}

// 创建 Agent
function createAgent(agentData, room, positionIndex) {
    const agentId = agentData.agentId;
    const state = agentData.state || 'idle';
    const area = STATE_TO_AREA[state] || 'breakroom';

    // 获取区域位置
    const areaPositions = AREA_POSITIONS[area] || AREA_POSITIONS.breakroom;
    const pos = areaPositions[positionIndex % areaPositions.length];

    const x = room.x + pos.x;
    const y = room.y + pos.y;

    // 创建角色精灵
    const charIndex = positionIndex % 8;
    const sprite = game.add.image(x, y, `char_${charIndex}`);
    sprite.setDisplaySize(60, 60);
    sprite.setDepth(100);

    // 状态指示器
    const stateColor = STATE_COLORS[state] || STATE_COLORS.idle;
    const indicator = game.add.circle(x + 25, y - 25, 8, stateColor);
    indicator.setStrokeStyle(2, 0xffffff);
    indicator.setDepth(101);

    // 名称标签
    const nameTag = game.add.text(x, y + 40, agentData.name || agentData.role, {
        fontSize: '14px',
        fill: '#ffffff',
        backgroundColor: '#1a1a2e',
        padding: { x: 6, y: 3 }
    }).setOrigin(0.5);
    nameTag.setDepth(102);

    // Agent 对象
    const agent = {
        id: agentId,
        data: agentData,
        sprite: sprite,
        indicator: indicator,
        nameTag: nameTag,
        currentX: x,
        currentY: y,
        targetX: x,
        targetY: y,
        currentState: state,
        currentArea: area,
        room: room
    };

    return agent;
}

// 更新 Agent 移动
function updateAgentMovement(agent, time, delta) {
    if (!agent.sprite) return;

    const dx = agent.targetX - agent.currentX;
    const dy = agent.targetY - agent.currentY;
    const distance = Math.sqrt(dx * dx + dy * dy);

    if (distance > 2) {
        // 移动速度
        const speed = 1.5;
        const moveX = (dx / distance) * speed;
        const moveY = (dy / distance) * speed;

        agent.currentX += moveX;
        agent.currentY += moveY;

        // 更新精灵位置
        agent.sprite.setPosition(agent.currentX, agent.currentY);
        agent.indicator.setPosition(agent.currentX + 25, agent.currentY - 25);
        agent.nameTag.setPosition(agent.currentX, agent.currentY + 40);

        // 添加轻微晃动效果
        const wobble = Math.sin(time / 200) * 0.5;
        agent.sprite.y += wobble;
    }
}

// 更新 Agent 状态
function updateAgentState(agent, newState, newDetail) {
    if (agent.currentState === newState) return;

    agent.currentState = newState;
    agent.data.state = newState;
    agent.data.detail = newDetail;

    // 更新状态指示器颜色
    const stateColor = STATE_COLORS[newState] || STATE_COLORS.idle;
    agent.indicator.setFillStyle(stateColor);

    // 计算新的目标位置
    const newArea = STATE_TO_AREA[newState] || 'breakroom';
    if (newArea !== agent.currentArea) {
        agent.currentArea = newArea;
        const areaPositions = AREA_POSITIONS[newArea] || AREA_POSITIONS.breakroom;
        const pos = areaPositions[0]; // 使用第一个位置

        agent.targetX = agent.room.x + pos.x;
        agent.targetY = agent.room.y + pos.y;
    }
}

// 更新所有团队
async function updateAllTeams() {
    try {
        const response = await fetch('/api/crewai/teams');
        const data = await response.json();

        if (!data.success) return;

        // 清除不存在的团队
        Object.keys(teams).forEach(teamId => {
            if (!data.teams.find(t => t.team_id === teamId)) {
                destroyTeam(teamId);
            }
        });

        // 更新或创建团队
        data.teams.forEach((teamData, index) => {
            if (!teams[teamData.team_id]) {
                // 创建新团队
                const room = createRoom(teamData, index);
                teams[teamData.team_id] = room;

                // 创建 Agents
                teamData.agents.forEach((agentConfig, agentIndex) => {
                    const agentData = {
                        agentId: `${teamData.team_id}_${agentConfig.role}`,
                        name: agentConfig.role,
                        role: agentConfig.role,
                        state: 'idle',
                        detail: '待命中'
                    };
                    const agent = createAgent(agentData, room, agentIndex);
                    room.agents[agentData.agentId] = agent;
                });
            }

            // 更新 Agent 状态
            updateTeamState(teamData.team_id);
        });
    } catch (e) {
        console.error('更新团队失败:', e);
    }
}

// 更新团队状态
async function updateTeamState(teamId) {
    try {
        const response = await fetch(`/api/crewai/teams/${teamId}/state`);
        const data = await response.json();

        if (!data.success || !data.state) return;

        const team = teams[teamId];
        if (!team) return;

        // 更新每个 Agent 的状态
        data.state.agents.forEach(agentData => {
            const agent = team.agents[agentData.agentId];
            if (agent) {
                updateAgentState(agent, agentData.state, agentData.detail);
            }
        });
    } catch (e) {
        console.error('更新团队状态失败:', e);
    }
}

// 销毁团队
function destroyTeam(teamId) {
    const team = teams[teamId];
    if (!team) return;

    // 销毁所有 Agent
    Object.values(team.agents).forEach(agent => {
        if (agent.sprite) agent.sprite.destroy();
        if (agent.indicator) agent.indicator.destroy();
        if (agent.nameTag) agent.nameTag.destroy();
    });

    // 销毁房间
    if (team.background) team.background.destroy();
    if (team.border) team.border.destroy();
    if (team.nameText) team.nameText.destroy();

    delete teams[teamId];
}

// 启动游戏
console.log('Initializing Phaser game...');
const phaserGame = new Phaser.Game(config);
console.log('Phaser game created');

// 暴露更新函数给外部调用
window.updateOfficeDisplay = function(teamState) {
    console.log('updateOfficeDisplay called with:', teamState);

    if (!teamState || !teamState.agents) {
        console.error('Invalid team state:', teamState);
        return;
    }

    // 更新 Agent 状态
    teamState.agents.forEach(agentData => {
        const teamId = teamState.team_id;
        const team = teams[teamId];

        if (team && team.agents) {
            const agent = team.agents[agentData.agentId];
            if (agent) {
                updateAgentState(agent, agentData.state, agentData.detail);
            }
        }
    });
};
