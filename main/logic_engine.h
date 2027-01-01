// Copyright (c) 2026 Panthera Research
// SPDX-License-Identifier: MIT

#ifndef LOGIC_ENGINE_H
#define LOGIC_ENGINE_H

class MainLoop;
class InputEvent;
class String;
class Variant;
template <class T>
class Ref;
template <class T>
class Vector;

// Internal interface for dispatching the logical part of the main loop.
// Main retains frame timing, physics synchronization and stepping, message
// queue flushing, navigation, rendering and audio updates. Implementations
// must not advance those services a second time.
//
// The host supplies the same live MainLoop for the entire lifecycle. It is
// borrowed for each call and remains owned by the platform's OS implementation.
// The engine must not delete it or retain it beyond its lifetime. Existing
// SceneTree access continues to refer to this canonical loop.
//
// The host serializes calls on the existing loop thread. If adopted, the host
// routes each lifecycle call and each platform-to-loop event through this
// interface exactly once. It must not also dispatch the same call directly to
// MainLoop. A forwarding implementation delegates to that loop once. Internal
// node notifications and other engine-internal calls keep their existing paths.
// Event arguments are borrowed for the duration of the call.
//
// Selection and fallback belong to the host before init. Switching a running
// loop is outside this contract.
class LogicEngine {
public:
	virtual ~LogicEngine() = default;

	virtual void init(MainLoop &p_loop) = 0;

	// Called around a fixed physics step in the order used by Main::iteration.
	virtual void iteration_prepare(MainLoop &p_loop) = 0;
	// The delta is supplied by Main. True requests exit, as in MainLoop.
	virtual bool iteration(MainLoop &p_loop, float p_delta) = 0;
	// The host calls this after completing the physics step, if not exiting.
	virtual void iteration_end(MainLoop &p_loop) = 0;

	// The host supplies the idle delta. True requests exit.
	virtual bool idle(MainLoop &p_loop, float p_delta) = 0;

	virtual void input_event(MainLoop &p_loop, const Ref<InputEvent> &p_event) = 0;
	virtual void input_text(MainLoop &p_loop, const String &p_text) = 0;
	virtual void notification(MainLoop &p_loop, int p_notification, bool p_reversed = false) = 0;
	virtual void drop_files(MainLoop &p_loop, const Vector<String> &p_files, int p_from_screen) = 0;
	virtual void global_menu_action(MainLoop &p_loop, const Variant &p_id, const Variant &p_meta) = 0;

	virtual void finish(MainLoop &p_loop) = 0;
};

#endif // LOGIC_ENGINE_H
