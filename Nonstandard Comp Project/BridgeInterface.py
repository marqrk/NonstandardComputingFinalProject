from enum import Enum
import serial

# Bridge Constants
BUFFER_SIZE = 32768
BLOCK_SIZE = int(BUFFER_SIZE/2)
SAMPLE_RATE = 500000
MAX_CHANNEL_COUNT = 4

COMMAND_TIMEOUT_TIME = 0.1

class configIDs(Enum):
    BLOCK_SIZE      = 0
    LAST_SAVE_TIME  = 1
    CHANNEL_COUNT   = 2
    LAST_SEND_TIME  = 3

class commandIDs(Enum):
    PC_2_BRIDGE     = 0
    BRIDGE_2_PC     = 1
    SEND_BLOCKS     = 2
    SEND_BUFFER     = 3

class BridgeInterface():
    def __init__(self):
        self.openPort = None
        self.channelCount = 0
        self.locked = False
    def connect(self, portName):
        try:
            self.openPort = serial.Serial(portName, 115200, timeout = COMMAND_TIMEOUT_TIME)
            ret, self.channelCount = self.readConfig(configIDs.CHANNEL_COUNT.value)
            print('Successful connection!')
            # TODO echo command to bridge to confirm connection
        except:
            self.openPort = None
            return False
        return True
    def ready(self):
        if (self.openPort == None): return False
        return True
    def flushReads(self):
        if (not self.ready()): return
        while (self.locked): print("Locked port...waiting to flush!")
        self.locked = True
        while (self.openPort.in_waiting): self.openPort.read(self.openPort.in_waiting)
        self.locked = False
    def writeConfig(self, configID, newConfig):
        if (not self.ready()): return False
        while (self.locked): print("Locked port...waiting to write cfg!")
        self.locked = True
        self.openPort.timeout = COMMAND_TIMEOUT_TIME
        self.openPort.write(bytes([commandIDs.PC_2_BRIDGE.value]))
        self.openPort.write(bytes([configID &0xFF]))
        self.openPort.write(bytes([(newConfig>>24)&0xFF, 
                                   (newConfig>>16)&0xFF,
                                   (newConfig>>8)&0xFF, 
                                    newConfig&0xFF]))
        # TODO this is kinda a hackyway to do this
        if (configID == configIDs.CHANNEL_COUNT.value): self.channelCount = newConfig
        self.locked = False
        return True
    def readConfig(self, configID):
        if (not self.ready()): return False, None
        self.flushReads()
        while (self.locked): print("Locked port...waiting to read cfg!")
        self.locked = True
        self.openPort.timeout = COMMAND_TIMEOUT_TIME
        self.openPort.write(bytes([commandIDs.BRIDGE_2_PC.value]))
        self.openPort.write(bytes([configID &0xFF]))
        configVal = int.from_bytes(self.openPort.read(4), "big")
        self.locked = False
        return True, configVal
    def readBuffer(self):
        if (not self.ready()): return False, None
        self.flushReads()
        while (self.locked): print("Locked port...waiting to read out buffer!")
        self.locked = True
        self.openPort.timeout = COMMAND_TIMEOUT_TIME
        self.openPort.write(bytes([commandIDs.SEND_BUFFER.value]))
        self.openPort.timeout = BUFFER_SIZE / SAMPLE_RATE + 1
        readBuffer = self.openPort.read(BUFFER_SIZE)
        self.locked = False
        return True, readBuffer
    def readBlocks(self, blockCount):
        if (not self.ready()): return False, None
        self.flushReads()
        while (self.locked): print("Locked port...waiting to read out blocks!")
        self.locked = True
        self.openPort.timeout = COMMAND_TIMEOUT_TIME
        self.openPort.write(bytes([commandIDs.SEND_BLOCKS.value]))
        self.openPort.write(bytes([(blockCount>>24)&0xFF, 
                                   (blockCount>>16)&0xFF,
                                   (blockCount>>8)&0xFF, 
                                    blockCount&0xFF]))
        self.openPort.timeout = BLOCK_SIZE * blockCount / SAMPLE_RATE + 1
        readBuffer = self.openPort.read(BLOCK_SIZE * blockCount)
        self.locked = False
        return True, readBuffer
    def rawRead(self):
        self.openPort.timeout = BLOCK_SIZE / SAMPLE_RATE + 1
        return (self.openPort.read(BLOCK_SIZE))
    def stepChannelCount(self, stepValue):
        if (not self.ready()): return False, None
        ret, currentCount = self.readConfig(configIDs.CHANNEL_COUNT.value)
        currentCount += stepValue
        self.channelCount = abs(currentCount%MAX_CHANNEL_COUNT)
        self.writeConfig(configIDs.CHANNEL_COUNT.value, self.channelCount)
        return True, self.channelCount