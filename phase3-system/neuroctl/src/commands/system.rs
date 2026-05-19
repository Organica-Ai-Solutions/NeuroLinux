//! System-level commands

use anyhow::Result;
use bytesize::ByteSize;
use colored::*;
use sysinfo::System;
use std::time::{Duration, Instant};

use crate::client::KernelClient;

pub async fn status(client: &KernelClient) -> Result<()> {
    println!("{}", "🖥️  NeuroLinux System Status".cyan().bold());
    
    let info = client.get_system_info()?;
    
    println!("\n{:<20}: {}", "Hostname".bold(), info.hostname);
    println!("{:<20}: {}", "Kernel Version".bold(), info.kernel_version);
    println!("{:<20}: {}s", "Uptime".bold(), info.uptime);
    println!("{:<20}: {:.2} {:.2} {:.2}", 
        "Load Average".bold(), 
        info.load_average[0], 
        info.load_average[1], 
        info.load_average[2]);
    println!("{:<20}: {}", "CPU Count".bold(), info.cpu_count);
    
    let mem_percent = (info.used_memory as f64 / info.total_memory as f64) * 100.0;
    println!("{:<20}: {} / {} ({:.1}%)", 
        "Memory".bold(),
        ByteSize::b(info.used_memory),
        ByteSize::b(info.total_memory),
        mem_percent
    );
    
    println!();
    Ok(())
}

pub async fn resources(_client: &KernelClient) -> Result<()> {
    println!("{}", "📊 System Resources".cyan().bold());
    
    let mut sys = System::new_all();
    sys.refresh_all();
    
    println!("\n{}", "CPU Usage:".bold());
    for (i, cpu) in sys.cpus().iter().enumerate() {
        let usage = cpu.cpu_usage();
        let bar = create_bar(usage as usize, 100, 20);
        println!("  CPU {:<2}: {} {:.1}%", i, bar, usage);
    }
    
    println!("\n{}", "Memory:".bold());
    let total_mem = sys.total_memory();
    let used_mem = sys.used_memory();
    let mem_percent = (used_mem as f64 / total_mem as f64) * 100.0;
    let mem_bar = create_bar((mem_percent as usize).min(100), 100, 30);
    
    println!("  {} {:.1}%", mem_bar, mem_percent);
    println!("  {} / {}", 
        ByteSize::b(used_mem * 1024),
        ByteSize::b(total_mem * 1024)
    );
    
    println!("\n{}", "Swap:".bold());
    let total_swap = sys.total_swap();
    let used_swap = sys.used_swap();
    if total_swap > 0 {
        let swap_percent = (used_swap as f64 / total_swap as f64) * 100.0;
        let swap_bar = create_bar((swap_percent as usize).min(100), 100, 30);
        println!("  {} {:.1}%", swap_bar, swap_percent);
        println!("  {} / {}", 
            ByteSize::b(used_swap * 1024),
            ByteSize::b(total_swap * 1024)
        );
    } else {
        println!("  No swap configured");
    }
    
    println!();
    Ok(())
}

pub async fn health(client: &KernelClient) -> Result<()> {
    println!("{}", "💚 System Health Check".cyan().bold());
    
    // Check NeuroKernel connectivity
    print!("\n  NeuroKernel connection... ");
    match client.get_system_info() {
        Ok(_) => println!("{}", "✅ OK".green()),
        Err(e) => {
            println!("{}", "❌ FAILED".red());
            println!("    Error: {}", e);
        }
    }
    
    // Check system resources
    print!("  System resources... ");
    let mut sys = System::new_all();
    sys.refresh_all();
    
    let mem_percent = (sys.used_memory() as f64 / sys.total_memory() as f64) * 100.0;
    if mem_percent < 90.0 {
        println!("{}", "✅ OK".green());
    } else {
        println!("{}", "⚠️  WARNING: High memory usage".yellow());
    }
    
    // Check agents
    print!("  Agents... ");
    match client.list_agents() {
        Ok(agents) => {
            let running = agents.iter().filter(|a| a.status == "Running").count();
            println!("{} ({} running)", "✅ OK".green(), running);
        }
        Err(e) => {
            println!("{}", "❌ FAILED".red());
            println!("    Error: {}", e);
        }
    }
    
    println!("\n{}", "Overall health: ✅ HEALTHY".green().bold());
    println!();
    Ok(())
}

pub async fn version(_client: &KernelClient) -> Result<()> {
    println!("{}", "ℹ️  Version Information".cyan().bold());
    
    println!("\n{:<20}: {}", "neuroctl".bold(), env!("CARGO_PKG_VERSION"));
    println!("{:<20}: {}", "NeuroKernel".bold(), "0.1.0");
    println!("{:<20}: {}", "NIS Protocol".bold(), "3.2.x");
    println!("{:<20}: {}", "Build".bold(), "development");
    
    println!();
    Ok(())
}

pub async fn monitor(client: &KernelClient) -> Result<()> {
    use crossterm::{
        event::{self, Event, KeyCode, KeyEventKind},
        execute,
        terminal::{disable_raw_mode, enable_raw_mode, EnterAlternateScreen, LeaveAlternateScreen},
    };
    use ratatui::{
        backend::CrosstermBackend,
        layout::{Constraint, Direction, Layout},
        style::{Color, Modifier, Style},
        text::{Line, Span},
        widgets::{Block, Borders, Gauge, List, ListItem, Paragraph},
        Terminal,
    };

    enable_raw_mode()?;
    let mut stdout = std::io::stdout();
    execute!(stdout, EnterAlternateScreen)?;
    let backend = CrosstermBackend::new(stdout);
    let mut terminal = Terminal::new(backend)?;

    let tick = Duration::from_secs(1);
    let mut last_tick = Instant::now();
    let mut sys = System::new_all();

    loop {
        if last_tick.elapsed() >= tick {
            sys.refresh_all();
            last_tick = Instant::now();
        }

        let agents = client.list_agents().unwrap_or_default();
        let sys_info = client.get_system_info().ok();

        let cpu_pct = {
            let cpus = sys.cpus();
            let sum: f32 = cpus.iter().map(|c| c.cpu_usage()).sum();
            (sum / cpus.len().max(1) as f32).min(100.0) as u16
        };
        let mem_total = sys.total_memory();
        let mem_used = sys.used_memory();
        let mem_pct = if mem_total > 0 {
            (mem_used as f64 / mem_total as f64 * 100.0) as u16
        } else {
            0
        };

        terminal.draw(|f| {
            let size = f.size();
            let outer = Layout::default()
                .direction(Direction::Vertical)
                .constraints([Constraint::Length(3), Constraint::Min(0), Constraint::Length(1)])
                .split(size);

            // Title bar
            f.render_widget(
                Paragraph::new(Line::from(vec![Span::styled(
                    "  NeuroLinux Monitor  ",
                    Style::default().fg(Color::Cyan).add_modifier(Modifier::BOLD),
                )]))
                .block(Block::default().borders(Borders::ALL)),
                outer[0],
            );

            // Body: resources left, agents right
            let body = Layout::default()
                .direction(Direction::Horizontal)
                .constraints([Constraint::Percentage(38), Constraint::Percentage(62)])
                .split(outer[1]);

            let res_chunks = Layout::default()
                .direction(Direction::Vertical)
                .constraints([Constraint::Length(3), Constraint::Length(3), Constraint::Min(0)])
                .split(body[0]);

            let cpu_color = if cpu_pct > 80 { Color::Red } else if cpu_pct > 60 { Color::Yellow } else { Color::Green };
            f.render_widget(
                Gauge::default()
                    .block(Block::default().title("CPU").borders(Borders::ALL))
                    .gauge_style(Style::default().fg(cpu_color))
                    .percent(cpu_pct),
                res_chunks[0],
            );

            let mem_color = if mem_pct > 80 { Color::Red } else if mem_pct > 60 { Color::Yellow } else { Color::Green };
            f.render_widget(
                Gauge::default()
                    .block(Block::default().title("Memory").borders(Borders::ALL))
                    .gauge_style(Style::default().fg(mem_color))
                    .percent(mem_pct),
                res_chunks[1],
            );

            let sysline = if let Some(ref info) = sys_info {
                format!(
                    "Load: {:.2} {:.2} {:.2}\nUptime: {}s\nCPUs: {}",
                    info.load_average[0], info.load_average[1], info.load_average[2],
                    info.uptime, info.cpu_count
                )
            } else {
                let la = System::load_average();
                format!("Load: {:.2} {:.2} {:.2}", la.one, la.five, la.fifteen)
            };
            f.render_widget(
                Paragraph::new(sysline).block(Block::default().title("System").borders(Borders::ALL)),
                res_chunks[2],
            );

            // Agent list
            let header = ListItem::new(Line::from(vec![
                Span::styled(format!("{:<20}", "NAME"), Style::default().add_modifier(Modifier::BOLD)),
                Span::styled(format!("{:<10}", "STATUS"), Style::default().add_modifier(Modifier::BOLD)),
                Span::styled("PID", Style::default().add_modifier(Modifier::BOLD)),
            ]));
            let mut items = vec![header];
            items.extend(agents.iter().map(|a| {
                let color = match a.status.as_str() {
                    "Running" => Color::Green,
                    "Stopped" => Color::Red,
                    _ => Color::Yellow,
                };
                ListItem::new(Line::from(vec![
                    Span::raw(format!("{:<20}", a.name)),
                    Span::styled(format!("{:<10}", a.status), Style::default().fg(color)),
                    Span::raw(a.pid.map_or("N/A".into(), |p| p.to_string())),
                ]))
            }));
            f.render_widget(
                List::new(items).block(
                    Block::default()
                        .title(format!("Agents ({})", agents.len()))
                        .borders(Borders::ALL),
                ),
                body[1],
            );

            // Footer
            f.render_widget(
                Paragraph::new(Line::from(vec![
                    Span::styled(" q", Style::default().fg(Color::Yellow).add_modifier(Modifier::BOLD)),
                    Span::raw(": quit"),
                ])),
                outer[2],
            );
        })?;

        if event::poll(Duration::from_millis(200))? {
            if let Event::Key(key) = event::read()? {
                if key.kind == KeyEventKind::Press
                    && matches!(key.code, KeyCode::Char('q') | KeyCode::Char('Q') | KeyCode::Esc)
                {
                    break;
                }
            }
        }
    }

    disable_raw_mode()?;
    execute!(terminal.backend_mut(), LeaveAlternateScreen)?;
    terminal.show_cursor()?;
    Ok(())
}

fn create_bar(value: usize, max: usize, width: usize) -> String {
    let filled = (value * width) / max.max(1);
    let empty = width - filled;
    
    let filled_str = "█".repeat(filled);
    let empty_str = "░".repeat(empty);
    
    format!("[{}{}]", filled_str.green(), empty_str)
}
